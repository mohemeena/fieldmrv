"""Manager configuration and report review, with revision checks."""
from datetime import datetime, timezone
from flask import Blueprint, request, abort, jsonify
from sqlalchemy import update
from .auth import current_user, require_role
from .extensions import db
from .models import Project, ProjectMember, User, Activity, ReviewFlag
from .routes import parse_uuid, membership, project_json, activity_json
from .evidence import validate_config

bp = Blueprint('reviews', __name__)


def body():
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        abort(400, description='Send a JSON object.')
    return value


@bp.patch('/projects/<project_id>/configuration')
def configure(project_id):
    user = current_user(); require_role(user, 'manager')
    pid = parse_uuid(project_id); membership(pid, user, 'manager')
    project = db.session.get(Project, pid) or abort(404)
    config = body()
    validate_config(project.project_type, config)
    project.evidence_config = config
    db.session.commit()
    return project_json(project)


@bp.get('/projects/<project_id>/reviewers')
def reviewers(project_id):
    user = current_user(); require_role(user, 'manager')
    pid = parse_uuid(project_id); membership(pid, user, 'manager')
    rows = db.session.query(User).join(ProjectMember, ProjectMember.user_id == User.id).filter(
        ProjectMember.project_id == pid, ProjectMember.role == 'manager', User.role == 'manager', User.is_active.is_(True)).all()
    return jsonify([{'id': str(u.id), 'full_name': u.full_name} for u in rows])


def clean_flag(data):
    allowed = {'id', 'rule_code', 'severity', 'message', 'status', 'resolution_note',
               'source', 'created_by', 'created_at', 'resolved_by', 'resolved_at', 'evidence_refs'}
    if (not isinstance(data, dict) or set(data) - allowed
        or not isinstance(data.get('rule_code'), str) or not 1 <= len(data['rule_code']) <= 100
        or not isinstance(data.get('message'), str) or not 1 <= len(data['message'].strip()) <= 1000
        or data.get('severity', 'warning') not in ('info', 'warning', 'error')
        or data.get('status', 'open') not in ('open', 'resolved', 'dismissed')
        or not isinstance(data.get('resolution_note', ''), str) or len(data.get('resolution_note', '')) > 1000):
        abort(400, description='Invalid review flag.')
    result = {k: data.get(k, default) for k, default in [('rule_code', ''), ('message', ''), ('severity', 'warning'), ('status', 'open'), ('resolution_note', '')]}
    if result['status'] != 'open' and not result['resolution_note'].strip():
        abort(400, description='Add a resolution note when resolving or dismissing a flag.')
    result['evidence_refs'] = data.get('evidence_refs',[])
    if not isinstance(result['evidence_refs'],list) or len(result['evidence_refs'])>5 or any(not isinstance(ref,str) or len(ref)>100 for ref in result['evidence_refs']):
        abort(400,description='Choose up to five field/photo references.')
    return result


def claim_revision(activity, revision, **values):
    if type(revision) is not int or revision < 0:
        abort(400, description='Provide the current report review revision.')
    result = db.session.execute(update(Activity).where(Activity.id == activity.id, Activity.review_revision == revision).values(
        review_revision=revision + 1, updated_at=datetime.now(timezone.utc), **values))
    if result.rowcount != 1:
        db.session.rollback(); abort(409, description='Report changed. Refresh before saving.')


@bp.patch('/activities/<activity_id>/review')
def review(activity_id):
    from .audit import snapshot, record_event
    user = current_user(); require_role(user, 'manager')
    a = db.session.get(Activity, parse_uuid(activity_id)) or abort(404)
    membership(a.project_id, user, 'manager')
    data = body()
    if set(data) - {'revision', 'status', 'reviewer_id', 'note', 'flags'}:
        abort(400, description='Unsupported review field.')
    status = data.get('status', a.status)
    if status not in ('submitted', 'flagged', 'approved', 'rejected'):
        abort(400, description='Choose in review, accepted, or rejected.')
    note = data.get('note', a.review_note or '')
    if not isinstance(note, str) or len(note) > 4000:
        abort(400, description='Review note must be at most 4000 characters.')
    if status == 'rejected' and not note.strip():
        abort(400, description='Explain what the worker needs to correct.')
    reviewer_value = data.get('reviewer_id', str(a.reviewer_id) if a.reviewer_id else None)
    reviewer = parse_uuid(reviewer_value) if reviewer_value else None
    if reviewer:
        target = db.session.get(User, reviewer)
        member = db.session.get(ProjectMember, (a.project_id, reviewer))
        if not target or not target.is_active or target.role != 'manager' or not member or member.role != 'manager':
            abort(400, description='Delegate to an active manager assigned to this project.')
    if status == 'approved' and db.session.query(Activity).filter_by(correction_of=a.id).first():
        abort(400, description='Review the newer corrected report instead of accepting its original.')
    flags = data.get('flags', activity_json(a)['flags'])
    if not isinstance(flags, list) or len(flags) > 30:
        abort(400, description='Provide at most 30 flags.')
    originals = db.session.query(ReviewFlag).filter_by(activity_id=a.id).all()
    by_id = {str(f.id): f for f in originals}
    seen, changes, new = set(), [], []
    for value in flags:
        clean = clean_flag(value)
        validate_refs(a,clean['evidence_refs'])
        original = by_id.get(str(value.get('id'))) if value.get('id') else next((f for f in originals if f.rule_code == clean['rule_code'] and f.message == clean['message']), None)
        if value.get('id') and not original:
            abort(400, description='That flag does not belong to this report.')
        if original:
            if original.id in seen:
                abort(400, description='A flag can only appear once.')
            seen.add(original.id)
            if any(getattr(original, key) != clean[key] for key in ('rule_code', 'message', 'severity')):
                abort(400, description='Existing flag details are preserved. Add a new flag to describe another issue.')
            if 'evidence_refs' in value and (original.evidence_refs or [])!=clean['evidence_refs']:
                abort(400,description='Existing flag references are preserved.')
            changes.append((original, clean))
        else:
            if clean['rule_code'].startswith(('PHOTO_GPS_', 'AI_REVIEW_', 'QUALITY_')):
                abort(400, description='System and AI flags can only be created by their respective reviewers.')
            if clean['status'] != 'open':
                abort(400, description='New flags must start open.')
            new.append(clean)
    if len(originals) + len(new) > 30:
        abort(400, description='A report supports at most 30 flags.')
    desired = {f.id: f.status for f in originals}
    desired.update({f.id: clean['status'] for f, clean in changes})
    if status == 'approved' and (new or any(s == 'open' for s in desired.values())):
        abort(400, description='Resolve or dismiss open flags before accepting the report.')
    before = snapshot(a)
    claim_revision(a, data.get('revision'), status=status, reviewer_id=reviewer, review_note=note)
    for flag, clean in changes:
        if flag.status == clean['status'] and (flag.resolution_note or '') == clean['resolution_note']:
            continue  # Preserve original resolver and time across unrelated reviews.
        flag.status = clean['status']; flag.resolution_note = clean['resolution_note']
        closed = flag.status != 'open'
        flag.resolved_by = user.id if closed else None
        flag.resolved_at = datetime.now(timezone.utc) if closed else None
    for clean in new:
        db.session.add(ReviewFlag(activity_id=a.id, source='human', created_by=user.id, **clean))
    record_event(a, user, 'reviewed', before)
    from .notifications import notify_review
    notify_review(a,before)
    db.session.commit()
    return activity_json(a)


@bp.post('/activities/<activity_id>/flags')
def human_flag(activity_id):
    from .audit import snapshot, record_event
    from .models import ReviewFlag
    import uuid
    user = current_user()
    a = db.session.get(Activity, parse_uuid(activity_id)) or abort(404)
    member = membership(a.project_id, user)
    if member.role != 'manager' and a.submitted_by != user.id:
        abort(403, description='You can only flag your own reports.')
    data = body()
    if set(data) - {'id', 'revision', 'message', 'severity', 'evidence_refs'}:
        abort(400, description='Provide flag ID, report revision, issue, and severity only.')
    fid = parse_uuid(data['id']) if data.get('id') else uuid.uuid4()
    existing = db.session.get(ReviewFlag, fid)
    if existing:
        if existing.activity_id == a.id and existing.created_by == user.id and existing.message == data.get('message') and existing.severity == data.get('severity', 'warning') and (existing.evidence_refs or [])==data.get('evidence_refs',[]):
            return activity_json(a)
        abort(409, description='Flag request conflicts with an existing flag.')
    clean = clean_flag({'rule_code': 'HUMAN_REPORTED', 'message': data.get('message'), 'severity': data.get('severity', 'warning'),'evidence_refs':data.get('evidence_refs',[])})
    validate_refs(a,clean['evidence_refs'])
    if db.session.query(ReviewFlag).filter_by(activity_id=a.id).count() >= 30:
        abort(400, description='A report supports at most 30 flags.')
    before = snapshot(a)
    claim_revision(a, data.get('revision'), status='flagged')
    db.session.add(ReviewFlag(id=fid, activity_id=a.id, source='human', created_by=user.id, **clean))
    record_event(a, user, 'flag_added', before)
    db.session.commit()
    return activity_json(a), 201



def validate_refs(activity,refs):
    from .models import Photo
    allowed={'report'}|{'field:'+key for key in activity.data}|{'photo:'+str(p.id) for p in db.session.query(Photo).filter_by(activity_id=activity.id).all()}
    if any(ref not in allowed for ref in refs):abort(400,description='Flag references must belong to this report.')
