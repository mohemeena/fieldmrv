"""Shared bounded photo validation for drafts and submitted evidence."""
import base64
import binascii
import warnings
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

register_heif_opener()
from flask import abort

MAX_PHOTO_BYTES = 10 * 1024 * 1024
MIME_ALIASES = {'image/jpg': 'image/jpeg', 'image/pjpeg': 'image/jpeg', 'image/heif': 'image/heic'}

HEIF_BRANDS = {b'heic', b'heix', b'hevc', b'hevx', b'mif1', b'msf1'}


def is_heif(raw):
    if len(raw) < 16 or raw[4:8] != b'ftyp': return False
    size = int.from_bytes(raw[:4], 'big')
    if size < 16 or size > len(raw): return False
    brands = [raw[8:12]] + [raw[pos:pos+4] for pos in range(16, min(size, 128), 4)]
    if any(brand in (b'avif', b'avis') for brand in brands): return False
    return any(brand in HEIF_BRANDS for brand in brands)


def display_photo(raw, mime):
    """Create a browser-compatible derivative; original bytes remain stored unchanged."""
    if mime not in ('image/heic', 'image/heif'): return raw, mime
    with Image.open(BytesIO(raw)) as image:
        check_dimensions(*image.size)
        preview = ImageOps.exif_transpose(image)
        preview.thumbnail((1600, 1600))
        output = BytesIO()
        preview.convert('RGB').save(output, format='JPEG', quality=85)
        return output.getvalue(), 'image/jpeg'


def decode_photo(photo):
    encoded = photo.get('base64', '')
    if not isinstance(encoded, str) or len(encoded) > ((MAX_PHOTO_BYTES + 2) // 3) * 4:
        abort(400, description='Each photo must be at most 10 MB.')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError, binascii.Error):
        abort(400, description='Invalid photo encoding.')
    detected = ('image/jpeg' if raw.startswith(b'\xff\xd8\xff') else
                'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else
                'image/webp' if raw.startswith(b'RIFF') and raw[8:12] == b'WEBP' else
                'image/heic' if is_heif(raw) else None)
    declared = photo.get('content_type', '')
    if not isinstance(declared, str):
        abort(400, description='Invalid photo format.')
    declared = MIME_ALIASES.get(declared.lower(), declared.lower())
    if not detected or declared and declared != detected or not 0 < len(raw) <= MAX_PHOTO_BYTES:
        abort(400, description='Use JPG/JPEG, PNG, WebP, or HEIC/HEIF photos, at most 10 MB each.')
    verify_image(raw, detected)
    return {**photo, 'content_type': detected}, raw


def verify_image(raw, mime):
    """Bound canvas size before decoding; reject animations, corruption and truncation."""
    try:
        if mime == 'image/png':
            if len(raw) < 24: raise ValueError()
            width=int.from_bytes(raw[16:20], 'big'); height=int.from_bytes(raw[20:24], 'big')
            check_dimensions(width, height)
            pos=8
            while pos+12 <= len(raw):
                size=int.from_bytes(raw[pos:pos+4], 'big'); kind=raw[pos+4:pos+8]
                if pos+12+size > len(raw) or kind == b'acTL': raise ValueError()
                pos += size+12
                if kind == b'IEND': break
        if mime == 'image/webp':
            pos=12
            while pos+8 <= len(raw):
                size=int.from_bytes(raw[pos+4:pos+8], 'little'); kind=raw[pos:pos+4]; data=raw[pos+8:pos+8+size]
                if len(data)!=size or kind in (b'ANIM', b'ANMF'): raise ValueError()
                if kind == b'VP8X':
                    if len(data)<10 or data[0]&2: raise ValueError()
                    check_dimensions(1+int.from_bytes(data[4:7], 'little'), 1+int.from_bytes(data[7:10], 'little'))
                elif kind == b'VP8L':
                    if len(data)<5 or data[0]!=47: raise ValueError()
                    bits=int.from_bytes(data[1:5], 'little'); check_dimensions((bits&16383)+1,((bits>>14)&16383)+1)
                elif kind == b'VP8 ':
                    if len(data)<10 or data[3:6]!=b'\x9d\x01\x2a': raise ValueError()
                    check_dimensions(int.from_bytes(data[6:8],'little')&16383,int.from_bytes(data[8:10],'little')&16383)
                pos += 8+size+(size%2)
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            with Image.open(BytesIO(raw)) as image:
                check_dimensions(*image.size)
                if getattr(image, 'n_frames', 1)!=1: raise ValueError()
                if image.format not in ('JPEG','PNG','WEBP','HEIF'): raise ValueError()
                image.verify()
            with Image.open(BytesIO(raw)) as image:
                image.load()
    except (OSError, ValueError, SyntaxError, IndexError, OverflowError, UnidentifiedImageError, Warning, Image.DecompressionBombError):
        abort(400, description='Photo is damaged, animated, unsupported, or exceeds 50 megapixels. Choose a readable JPG/JPEG, PNG, WebP or HEIC/HEIF original.')


def check_dimensions(width, height):
    if width <= 0 or height <= 0 or width > 12000 or height > 12000 or width*height > 50_000_000:
        raise ValueError('Image dimensions exceed evidence limit')
