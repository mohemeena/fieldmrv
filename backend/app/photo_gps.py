"""Extract GPS from image bytes and snapshot the site comparison at submission."""
import math
import warnings
from io import BytesIO
from .media import is_heif
from PIL import Image


def coordinate(parts, reference, positive, negative, limit):
    if isinstance(reference, bytes):
        reference = reference.decode('ascii')
    if reference not in (positive, negative) or len(parts) != 3:
        raise ValueError('Invalid GPS reference or coordinate')
    degrees, minutes, seconds = map(float, parts)
    if not all(math.isfinite(v) for v in (degrees, minutes, seconds)) or not 0 <= degrees <= limit or not 0 <= minutes < 60 or not 0 <= seconds < 60:
        raise ValueError('Invalid GPS components')
    value = degrees + minutes / 60 + seconds / 3600
    if value > limit:
        raise ValueError('GPS out of range')
    return value if reference == positive else -value


def exif_bytes(raw):
    """Read bounded EXIF chunks without decoding potentially huge image pixels."""
    if raw.startswith(b'\xff\xd8'):
        pos = 2
        while pos < len(raw):
            if raw[pos] != 0xff:
                raise ValueError('Invalid JPEG marker')
            while pos < len(raw) and raw[pos] == 0xff:
                pos += 1
            marker = raw[pos]; pos += 1
            if marker in (0xda, 0xd9):  # image scan or end
                return None
            if marker == 0x01 or 0xd0 <= marker <= 0xd8:
                continue
            size = int.from_bytes(raw[pos:pos + 2], 'big')
            if size < 2 or pos + size > len(raw):
                raise ValueError('Invalid JPEG segment')
            chunk = raw[pos + 2:pos + size]
            if marker == 0xe1 and chunk.startswith(b'Exif\x00\x00'):
                return chunk
            pos += size
        raise ValueError('Truncated JPEG')
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
        pos = 8
        while pos + 12 <= len(raw):
            size = int.from_bytes(raw[pos:pos + 4], 'big')
            kind = raw[pos + 4:pos + 8]
            if pos + size + 12 > len(raw):
                raise ValueError('Invalid PNG chunk')
            if kind == b'eXIf':
                if size > 256 * 1024:
                    raise ValueError('EXIF too large')
                return raw[pos + 8:pos + 8 + size]
            if kind == b'IEND':
                return None
            pos += size + 12
        raise ValueError('Truncated PNG')
    if raw.startswith(b'RIFF') and raw[8:12] == b'WEBP':
        end = int.from_bytes(raw[4:8], 'little') + 8
        if end > len(raw):
            raise ValueError('Truncated WebP')
        pos = 12
        while pos + 8 <= end:
            kind = raw[pos:pos + 4]
            size = int.from_bytes(raw[pos + 4:pos + 8], 'little')
            if pos + 8 + size > end:
                raise ValueError('Invalid WebP chunk')
            if kind == b'EXIF':
                if size > 256 * 1024:
                    raise ValueError('EXIF too large')
                return raw[pos + 8:pos + 8 + size]
            pos += 8 + size + (size % 2)
        return None
    if is_heif(raw):
        with Image.open(BytesIO(raw)) as image:
            chunk=image.info.get('exif')
            if chunk and len(chunk)>256*1024:raise ValueError('EXIF too large')
            return chunk or None
    raise ValueError('Unsupported image')


def extract_gps(raw):
    # Ignore all client-supplied coordinates; parse the original file's EXIF.
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            chunk = exif_bytes(raw)
            if chunk is None:
                return None, 'missing_gps'
            exif = Image.Exif(); exif.load(chunk)
            gps = exif.get_ifd(0x8825)
            if not gps:
                return None, 'missing_gps'
            return (coordinate(gps[2], gps[1], 'N', 'S', 90),
                    coordinate(gps[4], gps[3], 'E', 'W', 180)), None
    except (OSError, ValueError, TypeError, KeyError, IndexError, ZeroDivisionError, OverflowError, SyntaxError, Warning):
        return None, 'invalid_metadata'


def distance_m(lat1, lng1, lat2, lng2):
    a, b = math.radians(lat1), math.radians(lat2)
    dlat, dlng = b - a, math.radians(lng2 - lng1)
    h = math.sin(dlat / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(dlng / 2) ** 2
    return 6371008.8 * 2 * math.atan2(math.sqrt(min(1, max(0, h))), math.sqrt(max(0, 1 - h)))


def verify_photo(raw, site):
    point, problem = extract_gps(raw)
    snapshot = {'source': 'photo_exif', 'status': problem, 'latitude': point[0] if point else None,
                'longitude': point[1] if point else None, 'distance_m': None,
                'site_latitude': site.latitude, 'site_longitude': site.longitude,
                'radius_m': site.verification_radius_m}
    if point:
        if site.latitude is None or site.longitude is None:
            snapshot['status'] = 'site_unconfigured'
        else:
            distance = distance_m(*point, site.latitude, site.longitude)
            snapshot['distance_m'] = round(distance, 2)
            snapshot['status'] = 'matched' if distance <= site.verification_radius_m else 'outside_site'
    return snapshot


def flag_for(verification, category, index):
    status = verification['status']
    if status == 'matched':
        return None
    description = {
        'missing_gps': 'Photo has no embedded GPS coordinates.',
        'invalid_metadata': 'Photo GPS metadata is unreadable or invalid.',
        'site_unconfigured': 'The site has no saved coordinates for comparison.',
        'outside_site': f"Photo is {verification['distance_m']} m from the site; allowed distance is {verification['radius_m']} m.",
    }[status]
    return {'rule_code': 'PHOTO_GPS_' + status.upper(), 'severity': 'warning',
            'message': f'Photo {index + 1} ({category}): {description}', 'status': 'open'}
