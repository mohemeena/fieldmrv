"""Project APIs protected by session login and project membership roles."""
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify, abort, Response
from .auth import current_user, require_role
from .extensions import db
from .models import User, Project, ProjectMember, Site, Activity, Photo, Draft, ReviewFlag

from .evidence import requirements, validate_config, validate_activity
from sqlalchemy.exc import IntegrityError
import base64
import hashlib
import math
from .photo_gps import verify_photo, flag_for

bp = Blueprint("api", __name__)


# ---------- helpers ----------
def parse_uuid(value, field="id"):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        abort(400, description=f"{field} must be a valid UUID")


def parse_dt(value, field):
    if value in (None, ""):
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        abort(400, description=f"{field} must be an ISO-8601 timestamp")


def membership(project_id, user, role=None):
    m = db.session.get(ProjectMember, (project_id, user.id))
    if not m:
        abort(403, description="not a member of this project")
    if role and m.role != role:
        abort(403, description="Project manager permission required.")
    return m


def iso(dt):
    return dt.isoformat() if dt else None


def project_json(p):
    return {"id": str(p.id), "name": p.name, "project_type": p.project_type,
            "description": p.description, "evidence_config": p.evidence_config,
            "created_at": iso(p.created_at), "requirements": requirements(p)}


def site_json(s):
    return {"id": str(s.id), "project_id": str(s.project_id), "name": s.name,
            "latitude": s.latitude, "longitude": s.longitude, "notes": s.notes,
            "address": s.address, "verification_radius_m": s.verification_radius_m}


def activity_json(a):
    from .audit import flag_json, history_json
    correction = db.session.query(Activity).filter_by(correction_of=a.id).first()
    return {"id": str(a.id), "project_id": str(a.project_id), "site_id": str(a.site_id),
            "submitted_by": str(a.submitted_by), "submitted_by_name": db.session.get(User, a.submitted_by).full_name,
            "site_name": db.session.get(Site, a.site_id).name, "activity_type": a.activity_type,
            "status": a.status, "review_revision": a.review_revision, "reviewer_id": str(a.reviewer_id) if a.reviewer_id else None,
            "reviewer_name": db.session.get(User, a.reviewer_id).full_name if a.reviewer_id else None,
            "review_note": a.review_note, "flags": [flag_json(f) for f in db.session.query(ReviewFlag).filter_by(activity_id=a.id).order_by(ReviewFlag.created_at, ReviewFlag.id).all()],
            "history": history_json(a), "correction_of": str(a.correction_of) if a.correction_of else None,
            "corrected_by": str(correction.id) if correction else None, "data": a.data, "captured_at": iso(a.captured_at),
            "captured_lat": a.captured_lat, "captured_lng": a.captured_lng,
            "received_at": iso(a.received_at), "photos": [{"id": str(p.id), "url": f"/photos/{p.id}", "category": p.storage_key.split("|", 1)[0], "latitude": p.latitude, "longitude": p.longitude,
            "sha256": p.sha256, "taken_at": iso(p.taken_at), "content_type": p.content_type, "preview_url": f"/photos/{p.id}?preview=1" if p.content_type in ("image/heic", "image/heif") else f"/photos/{p.id}", "location_verification": p.location_verification or {"status": "not_checked"}} for p in db.session.query(Photo).filter_by(activity_id=a.id).all()]}


@bp.errorhandler(400)
@bp.errorhandler(401)
@bp.errorhandler(403)
def http_error(e):
    return jsonify(error=e.description), e.code


@bp.get("/health")
def health():
    return {"status": "ok"}


# ---------- projects ----------
@bp.post("/projects")
def create_project():
    user = current_user()
    require_role(user, "manager")
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        abort(400, description="Send a JSON object.")
    if not isinstance(body.get("name"),str) or not body["name"].strip() or len(body["name"].strip())>200:
        abort(400, description="name is required and must be at most 200 characters")
    if body.get("description") is not None and (not isinstance(body["description"],str) or len(body["description"])>4000):
        abort(400,description="Description must be text at most 4000 characters.")
    validate_config(body.get("project_type", "biochar"), body.get("evidence_config", {}))
    p = Project(name=body["name"].strip(), project_type=body.get("project_type", "biochar"),
                description=body.get("description"),
                evidence_config=body.get("evidence_config", {}), created_by=user.id)
    db.session.add(p); db.session.flush()
    db.session.add(ProjectMember(project_id=p.id, user_id=user.id, role="manager"))
    db.session.commit()
    return project_json(p), 201


@bp.get("/projects")
def list_projects():
    user = current_user()
    rows = (db.session.query(Project).join(ProjectMember, ProjectMember.project_id == Project.id)
            .filter(ProjectMember.user_id == user.id).order_by(Project.created_at).all())
    return jsonify([project_json(p) for p in rows])


@bp.get("/projects/<project_id>")
def get_project(project_id):
    user = current_user(); pid = parse_uuid(project_id)
    membership(pid, user)
    p = db.session.get(Project, pid) or abort(404)
    return project_json(p)


# ---------- sites ----------
@bp.post("/projects/<project_id>/sites")
def create_site(project_id):
    user = current_user(); pid = parse_uuid(project_id)
    membership(pid, user, "manager")
    require_role(user, "manager")
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        abort(400, description="Send a JSON object.")
    if not isinstance(body.get("name"),str) or not body["name"].strip() or len(body["name"].strip())>200:
        abort(400, description="name is required and must be at most 200 characters")
    if body.get("notes") is not None and (not isinstance(body["notes"],str) or len(body["notes"])>4000):
        abort(400,description="Site notes must be text at most 4000 characters.")
    location = validate_site_location(body)
    s = Site(project_id=pid, name=body["name"].strip(), notes=body.get("notes"), **location)
    db.session.add(s); db.session.commit()
    return site_json(s), 201


@bp.get("/projects/<project_id>/sites")
def list_sites(project_id):
    user = current_user(); pid = parse_uuid(project_id)
    membership(pid, user)
    rows = db.session.query(Site).filter_by(project_id=pid).order_by(Site.created_at).all()
    return jsonify([site_json(s) for s in rows])


def clear_submitted_draft(aid, user, draft_id=None):
    # Preserve a newer unrelated draft, but never restore an acknowledged request.
    from sqlalchemy import update
    saved = db.session.get(Draft, user.id)
    if saved is None and draft_id:
        db.session.add(Draft(user_id=user.id,payload=None,revision=1));return
    if saved and saved.payload and ((saved.payload.get('pending') or {}).get('id') == str(aid) or draft_id and saved.payload.get('record_id')==str(draft_id)):
        db.session.execute(update(Draft).where(Draft.user_id == user.id, Draft.revision == saved.revision).values(
            payload=None, revision=saved.revision + 1, mutation_id=None, updated_at=db.func.now()))


# ---------- activities ----------
@bp.put("/activities/<activity_id>")
def upsert_activity(activity_id):
    """Idempotent submit. The device generates the UUID, so retrying the same
    request after a flaky connection never creates a duplicate."""
    user = current_user(); require_role(user, "field_worker"); aid = parse_uuid(activity_id, "activity id")
    existing = db.session.get(Activity, aid)
    if existing:
        membership(existing.project_id, user)
        if existing.submitted_by != user.id:
            abort(403, description="You can only retry your own submissions.")
        clear_submitted_draft(aid, user, existing.client_draft_id)
        db.session.commit()
        return activity_json(existing), 200  # submitted records are immutable in v1

    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        abort(400, description="Send a JSON object.")
    pid = parse_uuid(body.get("project_id"), "project_id")
    sid = parse_uuid(body.get("site_id"), "site_id")
    membership(pid, user)
    site = db.session.get(Site, sid)
    if not site or site.project_id != pid:
        abort(400, description="site does not belong to this project")
    project = db.session.get(Project, pid)
    from .uploads import resolve_photos
    body,upload_sessions=resolve_photos(body,pid,user)
    draft_id=parse_uuid(body['draft_id'],'draft_id') if body.get('draft_id') else None
    rules, captured, photos = validate_activity(project, body)
    data = body.get("data", {})
    if not isinstance(data, dict):
        abort(400, description="data must be an object")

    original = None
    original_before = None
    if body.get('correction_of'):
        from .reviews import claim_revision
        from .audit import snapshot
        original = correction_parent(body['correction_of'], user)
        if original.project_id != pid:
            abort(400, description='A correction must stay in the original project.')
        original_before = snapshot(original)
        claim_revision(original, body.get('correction_revision'))
    a = Activity(id=aid, project_id=pid, site_id=sid, submitted_by=user.id,
                 activity_type=rules["activity_type"],
                 status="submitted", data=data, client_draft_id=draft_id, correction_of=original.id if original else None,
                 captured_at=captured,
                 captured_lat=body.get("captured_lat"), captured_lng=body.get("captured_lng"))
    db.session.add(a)
    from .quality import quality_flags
    for index, (photo, raw) in enumerate(photos):
        photo_id=uuid.uuid4();digest=hashlib.sha256(raw).hexdigest()
        verification = verify_photo(raw, site)
        flag = flag_for(verification, photo["category"], index)
        if flag:
            a.status = "flagged"
            db.session.add(ReviewFlag(activity_id=aid, evidence_refs=['photo:'+str(photo_id)], **flag))
        taken,issues=quality_flags(project,raw,digest,photo_id,photo['category'],captured,data,original)
        for issue in issues:
            a.status='flagged';db.session.add(ReviewFlag(activity_id=aid,**issue))
        # Store bounded evidence in the database so record + photos commit atomically.
        db.session.add(Photo(id=photo_id, activity_id=aid, taken_at=taken,
                             storage_key=photo['category'] + '|' + base64.b64encode(raw).decode(),
                             content_type=photo['content_type'], latitude=verification['latitude'], longitude=verification['longitude'],
                             location_verification=verification, sha256=digest))
    try:
        from .audit import record_event
        record_event(a, user, 'submitted', correction_of=str(original.id) if original else None)
        if original:
            record_event(original, user, 'correction_submitted', original_before, correction_id=str(a.id))
        for upload in upload_sessions:
            upload.status='used';upload.used_by=aid
            from .models import UploadChunk
            db.session.query(UploadChunk).filter_by(upload_id=upload.id).delete()
        clear_submitted_draft(aid, user, draft_id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = db.session.get(Activity, aid)
        if not existing or existing.submitted_by != user.id or existing.project_id != pid:
            abort(409, description='Submission conflict; refresh and retry.')
        return activity_json(existing), 200
    return activity_json(a), 201


@bp.get("/activities/<activity_id>")
def get_activity(activity_id):
    user = current_user()
    a = db.session.get(Activity, parse_uuid(activity_id)) or abort(404)
    member = membership(a.project_id, user)
    if member.role != "manager" and a.submitted_by != user.id:
        abort(403, description="You can only view your own submissions.")
    return activity_json(a)


@bp.get("/projects/<project_id>/activities")
def list_activities(project_id):
    user = current_user(); pid = parse_uuid(project_id)
    member = membership(pid, user)
    q = db.session.query(Activity).filter_by(project_id=pid)
    if member.role != "manager":
        q = q.filter_by(submitted_by=user.id)
    if request.args.get("status"):
        q = q.filter_by(status=request.args["status"])
    if request.args.get("site_id"):
        q = q.filter_by(site_id=parse_uuid(request.args["site_id"], "site_id"))
    if request.args.get('queue'):
        if member.role != 'manager': abort(403, description='Project manager permission required.')
        from .workflow import queue_condition, current_condition
        q = q.filter(current_condition(), queue_condition(request.args['queue']))
        return jsonify([activity_json(a) for a in q.order_by(Activity.received_at, Activity.id).all()])
    return jsonify([activity_json(a) for a in q.order_by(Activity.received_at.desc()).all()])


@bp.get('/photos/<photo_id>')
def get_photo(photo_id):
    user = current_user()
    photo = db.session.get(Photo, parse_uuid(photo_id)) or abort(404)
    activity = db.session.get(Activity, photo.activity_id)
    member = membership(activity.project_id, user)
    if member.role != 'manager' and activity.submitted_by != user.id:
        abort(403, description='You can only view your own evidence.')
    encoded = photo.storage_key.split('|', 1)
    if len(encoded) != 2:
        abort(404)
    raw=base64.b64decode(encoded[1]);mime=photo.content_type
    if request.args.get('preview')=='1':
        from .media import display_photo
        raw,mime=display_photo(raw,mime)
    return Response(raw, mimetype=mime,
                    headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})


# Site coordinates define the comparison point. An address is a descriptive label;
# the manager confirms the actual point using the map or coordinate inputs.
def validate_site_location(body):
    lat, lng = body.get('latitude'), body.get('longitude')
    if (lat is None) != (lng is None):
        abort(400, description='Provide both site latitude and longitude.')
    for key, value, limit in [('latitude', lat, 90), ('longitude', lng, 180)]:
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit):
            abort(400, description=f'{key} must be a finite coordinate between {-limit} and {limit}.')
    radius = body.get('verification_radius_m', 100)
    if type(radius) is not int or not 1 <= radius <= 100000:
        abort(400, description='Allowed distance must be a whole number from 1 to 100000 metres.')
    address = body.get('address', '')
    if not isinstance(address, str) or len(address) > 500:
        abort(400, description='Address must be text at most 500 characters.')
    return {'latitude': lat, 'longitude': lng, 'verification_radius_m': radius, 'address': address.strip()}


@bp.patch('/projects/<project_id>/sites/<site_id>')
def update_site_location(project_id, site_id):
    user = current_user(); require_role(user, 'manager')
    pid = parse_uuid(project_id); membership(pid, user, 'manager')
    site = db.session.get(Site, parse_uuid(site_id)) or abort(404)
    if site.project_id != pid:
        abort(404)
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) - {'latitude', 'longitude', 'address', 'verification_radius_m'}:
        abort(400, description='Provide site coordinates, address, and allowed distance only.')
    previous = {'latitude': site.latitude, 'longitude': site.longitude, 'address': site.address or '', 'verification_radius_m': site.verification_radius_m}
    location = validate_site_location({**previous, **body})
    for key, value in location.items():
        setattr(site, key, value)
    db.session.commit()
    return site_json(site)



def correction_parent(activity_id, user):
    original = db.session.get(Activity, parse_uuid(activity_id)) or abort(404)
    membership(original.project_id, user)
    if original.submitted_by != user.id:
        abort(403, description='You can only correct your own reports.')
    if original.status not in ('flagged', 'rejected'):
        abort(400, description='Corrections are available for flagged or rejected reports.')
    if db.session.query(Activity).filter_by(correction_of=original.id).first():
        abort(409, description='This report already has a correction. Open the newer report.')
    return original


@bp.get('/activities/<activity_id>/correction')
def prepare_correction(activity_id):
    user = current_user(); require_role(user, 'field_worker')
    original = correction_parent(activity_id, user)
    photos = []
    for photo in db.session.query(Photo).filter_by(activity_id=original.id).order_by(Photo.created_at, Photo.id).all():
        category, encoded = photo.storage_key.split('|', 1)
        photos.append({'category': category, 'content_type': photo.content_type, 'base64': encoded})
    return jsonify(project_id=str(original.project_id), site_id=str(original.site_id), data=original.data,
                   correction_of=str(original.id), correction_revision=original.review_revision, photos=photos), {'Cache-Control': 'no-store'}
