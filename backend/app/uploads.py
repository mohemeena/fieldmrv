"""Private 256 KiB resumable evidence uploads with checksum verification."""
import base64
import hashlib
import re
from datetime import datetime, timedelta, timezone
from flask import Blueprint, abort, current_app, request
from sqlalchemy import update, func
from sqlalchemy.exc import IntegrityError
from .extensions import db
from .auth import current_user, require_role
from .models import UploadSession, UploadChunk, User, Project
from .routes import parse_uuid, membership
from .media import decode_photo, MAX_PHOTO_BYTES
from .evidence import TEMPLATES

bp=Blueprint('uploads',__name__)
CHUNK_BYTES=256*1024


def serialize(row):
    return {'id':str(row.id),'received_bytes':row.received_bytes,'total_bytes':row.total_bytes,
            'status':row.status,'chunk_bytes':CHUNK_BYTES,'sha256':row.sha256}


def owned(upload_id,lock=False):
    user=current_user();require_role(user,'field_worker')
    uid=parse_uuid(upload_id)
    row=(db.session.query(UploadSession).filter_by(id=uid).with_for_update().populate_existing().first() if lock else db.session.get(UploadSession,uid)) or abort(404)
    if row.user_id!=user.id:abort(403,description='This upload belongs to another worker.')
    membership(row.project_id,user)
    expiry=row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
    if expiry<=datetime.now(timezone.utc):abort(410,description='Upload expired. Start a new upload; your device copy is preserved.')
    return row


@bp.post('/uploads')
def start():
    user=current_user();require_role(user,'field_worker')
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or set(data)!={'id','project_id','category','content_type','sha256','total_bytes'}:
        abort(400,description='Provide upload ID, project, category, MIME, checksum and byte count.')
    uid=parse_uuid(data['id']);pid=parse_uuid(data['project_id']);membership(pid,user)
    if (type(data['total_bytes']) is not int or not 0<data['total_bytes']<=MAX_PHOTO_BYTES
        or not isinstance(data['sha256'],str) or not re.fullmatch('[a-f0-9]{64}',data['sha256'])
        or data['content_type'] not in ('image/jpeg','image/png','image/webp','image/heic','image/heif')
        or data['category'] not in {c for t in TEMPLATES.values() for c in t['photos']}):
        abort(400,description='Invalid photo metadata or size; each original must be at most 10 MB.')
    existing=db.session.get(UploadSession,uid)
    if existing:
        row=owned(uid)
        if any(getattr(row,k)!=data[k] for k in ('category','content_type','sha256','total_bytes')) or row.project_id!=pid:
            abort(409,description='Upload ID was used for different evidence.')
        return serialize(row)
    project=db.session.get(Project,pid)
    if data['category'] not in TEMPLATES[project.project_type]['photos']:abort(400,description='Photo category does not belong to this project.')
    db.session.query(User).filter_by(id=user.id).with_for_update().first()
    now=datetime.now(timezone.utc)
    active=db.session.query(func.coalesce(func.sum(UploadSession.total_bytes),0)).filter(
        UploadSession.user_id==user.id,UploadSession.status.in_(('uploading','complete')),UploadSession.expires_at>now).scalar()
    if active+data['total_bytes']>100*1024*1024:abort(429,description='Upload staging limit reached. Finish queued reports or wait for expired uploads to be cleaned up.')
    row=UploadSession(id=uid,user_id=user.id,project_id=pid,category=data['category'],content_type=data['content_type'],
        sha256=data['sha256'],total_bytes=data['total_bytes'],received_bytes=0,status='uploading',expires_at=now+timedelta(days=2))
    db.session.add(row)
    try:db.session.commit()
    except IntegrityError:
        db.session.rollback();abort(409,description='Upload initialization changed. Retry the same request.')
    return serialize(row),201


@bp.get('/uploads/<upload_id>')
def status(upload_id):return serialize(owned(upload_id)),{'Cache-Control':'no-store'}


@bp.put('/uploads/<upload_id>/chunks')
def chunk(upload_id):
    row=owned(upload_id)
    try:offset=int(request.args.get('offset',''))
    except ValueError:abort(400,description='Provide a nonnegative byte offset.')
    if offset<0:abort(400,description='Invalid offset.')
    if request.content_length is None or not 0<request.content_length<=CHUNK_BYTES:abort(413,description='Upload chunks must be 1 to 262144 bytes.')
    raw=request.get_data(cache=False)
    if len(raw)>CHUNK_BYTES or not raw:abort(413)
    prior=db.session.get(UploadChunk,(row.id,offset))
    if prior:
        if prior.data!=raw:abort(409,description='A retry contains different bytes.')
        return serialize(row)
    if row.status!='uploading' or offset+len(raw)>row.total_bytes:abort(409,description='Upload is complete or chunk exceeds its expected size.')
    result=db.session.execute(update(UploadSession).where(UploadSession.id==row.id,UploadSession.received_bytes==offset,
        UploadSession.status=='uploading').values(received_bytes=offset+len(raw)))
    if result.rowcount!=1:db.session.rollback();abort(409,description='Offset changed. Check upload status and resume.')
    db.session.add(UploadChunk(upload_id=row.id,offset=offset,data=raw));db.session.commit()
    return serialize(row)


def assembled(row):
    return b''.join(c.data for c in db.session.query(UploadChunk).filter_by(upload_id=row.id).order_by(UploadChunk.offset).all())


@bp.post('/uploads/<upload_id>/complete')
def complete(upload_id):
    row=owned(upload_id,lock=True)
    if row.status in ('complete','used'):return serialize(row)
    if row.received_bytes!=row.total_bytes:abort(409,description='Some photo bytes are still missing.')
    raw=assembled(row)
    if len(raw)!=row.total_bytes or hashlib.sha256(raw).hexdigest()!=row.sha256:abort(400,description='Photo checksum does not match. Start a new upload.')
    decode_photo({'content_type':row.content_type,'base64':base64.b64encode(raw).decode()})
    row.status='complete';db.session.commit();return serialize(row)


def resolve_photos(body,pid,user):
    photos=body.get('photos',[])
    if not isinstance(photos,list) or len(photos)>8:abort(400,description='Provide up to eight photos.')
    result=[];sessions=[]
    for photo in photos:
        if not isinstance(photo,dict):abort(400,description='Each photo must be an object.')
        if 'upload_id' not in photo:result.append(photo);continue
        if set(photo)!={'upload_id','category'}:abort(400,description='Use upload_id and category only for staged evidence.')
        row=owned(photo['upload_id'],lock=True)
        if row.project_id!=pid or row.category!=photo['category'] or row.status!='complete':
            abort(400,description='Staged evidence is incomplete, already used, or belongs to another project/category.')
        result.append({'category':row.category,'content_type':row.content_type,'base64':base64.b64encode(assembled(row)).decode()});sessions.append(row)
    return {**body,'photos':result},sessions


@bp.cli.command('cleanup')
def cleanup():
    rows=db.session.query(UploadSession).filter(UploadSession.expires_at<=datetime.now(timezone.utc)).all()
    for row in rows:
        db.session.query(UploadChunk).filter_by(upload_id=row.id).delete();db.session.delete(row)
    db.session.commit();print(f'Removed {len(rows)} expired upload sessions.')


@bp.delete('/uploads/<upload_id>')
def cancel(upload_id):
    row=owned(upload_id,lock=True)
    if row.status=='used':abort(409,description='Submitted evidence cannot be removed here.')
    db.session.query(UploadChunk).filter_by(upload_id=row.id).delete();db.session.delete(row);db.session.commit()
    return {},200
