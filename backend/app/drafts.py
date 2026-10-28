"""Private account drafts with optimistic revisions and idempotent saves."""
import math
import uuid
from flask import Blueprint, abort, jsonify, request
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from .auth import current_user, require_role
from .extensions import db
from .models import Draft, Project, Site
from .routes import membership, parse_uuid
from .evidence import requirements, validate_activity

bp = Blueprint('drafts', __name__)


def serialize(row):
    return {'revision': row.revision if row else 0, 'draft': row.payload if row else None}


def validate_payload(payload, user):
    if not isinstance(payload, dict) or set(payload)-{'fields', 'locationData', 'photos', 'pending', 'record_id'} or not {'fields','locationData','photos','pending'}.issubset(payload):
        abort(400, description='Provide draft fields, locationData, photos, and pending.')
    if payload.get('record_id'):parse_uuid(payload['record_id'],'record_id')
    fields, gps, photos = payload['fields'], payload['locationData'], payload['photos']
    if not isinstance(fields, dict) or not isinstance(gps, dict) or not isinstance(photos, dict):
        abort(400, description='Draft fields, GPS and photos must be objects.')
    project = None
    if fields.get('project'):
        pid = parse_uuid(fields['project'], 'project')
        membership(pid, user)
        project = db.session.get(Project, pid) or abort(404)
    if fields.get('site'):
        site = db.session.get(Site, parse_uuid(fields['site'], 'site'))
        if not project or not site or site.project_id != project.id:
            abort(400, description='Draft site does not belong to this project.')
    allowed = {'project', 'site', 'batch', 'notes', 'correction_of', 'correction_revision'}
    if project:
        allowed |= {f['key'] for f in requirements(project)['fields']}
    if set(fields) - allowed or any(not isinstance(v, str) or len(v) > (4000 if k == 'notes' else 200) for k, v in fields.items()):
        abort(400, description='Invalid draft fields or text length.')
    if set(gps) - {'captured_lat', 'captured_lng'}:
        abort(400, description='Invalid draft GPS fields.')
    for key, value in gps.items():
        limit = 90 if key == 'captured_lat' else 180
        if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit:
            abort(400, description='Invalid draft GPS coordinates.')
    categories = requirements(project)['photos'] if project else []
    count = 0
    for category, items in photos.items():
        if category not in categories or not isinstance(items, list):
            abort(400, description='Invalid draft photo category.')
        count += len(items)
        for photo in items:
            if not isinstance(photo, dict) or set(photo) != {'category', 'content_type', 'base64'} or photo['category'] != category:
                abort(400, description='Invalid draft photo.')
            from .media import decode_photo
            decode_photo(photo)
    if count > 8:
        abort(400, description='At most eight draft photos are allowed.')
    pending = payload['pending']
    if pending is not None:
        if not project or not isinstance(pending, dict) or set(pending) != {'id', 'body'} or not isinstance(pending['body'], dict):
            abort(400, description='Invalid pending submission.')
        parse_uuid(pending['id'])
        body = pending['body']
        if body.get('project_id') != fields.get('project') or body.get('site_id') != fields.get('site'):
            abort(400, description='Pending submission must match draft project and site.')
        if 'photos' in body:
            abort(400, description='Store pending photo bytes in draft photos only.')
        validate_activity(project, {**body, 'photos': [photo for items in photos.values() for photo in items]})


@bp.get('/draft')
def get_draft():
    user = current_user(); require_role(user, 'field_worker')
    return jsonify(serialize(db.session.get(Draft, user.id))), {'Cache-Control': 'no-store'}


@bp.put('/draft')
def save_draft():
    user = current_user(); require_role(user, 'field_worker')
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or type(body.get('revision')) is not int or body['revision'] < 0:
        abort(400, description='Provide a nonnegative draft revision.')
    mutation = parse_uuid(body.get('mutation_id'), 'mutation_id')
    row = db.session.get(Draft, user.id)
    if row and row.mutation_id == mutation:
        return jsonify(serialize(row))
    if body['revision'] != (row.revision if row else 0):
        return jsonify(error='This draft changed on another device.', **serialize(row)), 409
    validate_payload(body.get('draft'), user)
    if row:
        result = db.session.execute(update(Draft).where(Draft.user_id == user.id, Draft.revision == body['revision']).values(
            payload=body['draft'], revision=body['revision'] + 1, mutation_id=mutation, updated_at=db.func.now()))
        if result.rowcount != 1:
            db.session.rollback()
            return jsonify(error='This draft changed on another device.', **serialize(db.session.get(Draft, user.id))), 409
    else:
        db.session.add(Draft(user_id=user.id, payload=body['draft'], revision=1, mutation_id=mutation))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error='This draft changed on another device.', **serialize(db.session.get(Draft, user.id))), 409
    return jsonify(serialize(db.session.get(Draft, user.id)))
