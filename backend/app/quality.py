"""Deterministic, explainable evidence quality findings, scoped to one project."""
from datetime import datetime,timezone,timedelta,date
from io import BytesIO
from PIL import Image
from .extensions import db
from .models import Activity,Photo


def timestamp_metadata(raw):
    try:
        with Image.open(BytesIO(raw)) as image:
            exif=image.getexif(); detail=exif.get_ifd(0x8769)
            stamp=detail.get(0x9003) or exif.get(0x9003)
            offset=detail.get(0x9011) or exif.get(0x9011)
            if not stamp:return None,False
            local=datetime.strptime(str(stamp),'%Y:%m:%d %H:%M:%S')
            if offset:
                signed=1 if str(offset)[0]=='+' else -1
                hours,minutes=map(int,str(offset)[1:].split(':'))
                if hours>23 or minutes>59:return None,False
                return local.replace(tzinfo=timezone(signed*timedelta(hours=hours,minutes=minutes))).astimezone(timezone.utc),True
            return local,False
    except (OSError,ValueError,TypeError,KeyError,IndexError):return None,False


def ancestors(parent):
    ids=set()
    while parent is not None and parent.id not in ids and len(ids)<100:
        ids.add(parent.id);parent=db.session.get(Activity,parent.correction_of) if parent.correction_of else None
    return ids


def quality_flags(project,raw,digest,photo_id,category,captured,data,parent=None):
    flags=[];lineage=ancestors(parent)
    duplicate=db.session.query(Photo.id).join(Activity,Activity.id==Photo.activity_id).filter(
        Activity.project_id==project.id,Photo.sha256==digest)
    if lineage:duplicate=duplicate.filter(~Activity.id.in_(lineage))
    if duplicate.first():flags.append({'rule_code':'QUALITY_REUSED_PHOTO','message':f'{category}: this exact photo was used in another report in this project. A manager should investigate.'})
    taken,has_zone=timestamp_metadata(raw)
    if taken:
        captured_utc=captured.astimezone(timezone.utc)
        # Without an EXIF timezone compare dates with a one-day tolerance, not invented instants.
        delta=(taken-captured_utc).total_seconds() if has_zone else (taken.date()-captured_utc.date()).days*86400
        if delta>(300 if has_zone else 86400):flags.append({'rule_code':'QUALITY_PHOTO_TIME_FUTURE','message':f'{category}: photo capture time is later than the report capture time. Check device clocks and source evidence.'})
        age=(captured_utc.date()-taken.date()).days
        if age>(project.evidence_config or {}).get('max_photo_age_days',365):
            flags.append({'rule_code':'QUALITY_STALE_PHOTO','message':f'{category}: photo is {age} days older than the report capture date.'})
        dates=[]
        for key,value in data.items():
            if key.endswith('_date') and isinstance(value,str):
                try:dates.append(date.fromisoformat(value))
                except ValueError:pass
        if dates and all(abs((taken.date()-d).days)>1 for d in dates):
            flags.append({'rule_code':'QUALITY_PHOTO_DATE_MISMATCH','message':f'{category}: embedded photo date differs from the activity date by more than one day. Check whether this is supporting or unrelated evidence.'})
    for flag in flags:flag.update(severity='warning',status='open',source='system',evidence_refs=['photo:'+str(photo_id)])
    return taken if has_zone else None,flags
