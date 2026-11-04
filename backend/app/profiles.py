"""Role-aware people and report summaries; shared projects never grant worker-to-worker access."""
from datetime import datetime, timedelta, timezone
from flask import Blueprint, abort, jsonify, render_template, request
from sqlalchemy import or_, select, func
from .auth import current_user, require_role
from .extensions import db
from .models import User, Project, ProjectMember, Activity, Site, ReviewEvent
from .routes import parse_uuid
from .audit import utc_iso

bp = Blueprint('profiles', __name__)


@bp.get('/my/corrections')
def corrections():
    user = current_user(); require_role(user, 'field_worker')
    corrected = select(Activity.correction_of).where(Activity.correction_of.is_not(None))
    query = db.session.query(Activity).filter(Activity.submitted_by == user.id,
        Activity.project_id.in_(member_projects(user)), Activity.status == 'rejected', ~Activity.id.in_(corrected))
    count = query.count(); reports = []
    for activity in query.order_by(Activity.updated_at.desc(), Activity.id).limit(100):
        project = db.session.get(Project, activity.project_id); site = db.session.get(Site, activity.site_id)
        reviewed = db.session.query(ReviewEvent).filter_by(activity_id=activity.id, action='reviewed').order_by(ReviewEvent.revision.desc()).first()
        reports.append({'id': str(activity.id), 'project_id': str(project.id), 'project': project.name,
            'site': site.name, 'note': activity.review_note or '', 'returned_by': reviewed.actor_name if reviewed else None,
            'updated_at': utc_iso(activity.updated_at)})
    return {'reports': reports, 'count': count, 'truncated': count > len(reports)}


def member_projects(user):
    return select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)


def visible_people(viewer):
    query = db.session.query(User)
    if viewer.role == 'admin':
        return query
    query = query.filter(User.is_active.is_(True))
    shared = select(ProjectMember.user_id).where(ProjectMember.project_id.in_(member_projects(viewer)))
    condition = User.id.in_(shared)
    if viewer.role == 'field_worker':
        condition = condition & (User.role == 'manager')
    return query.filter(or_(User.id == viewer.id, condition))


def identity(user):
    return {'id': str(user.id), 'username': user.username, 'full_name': user.full_name, 'role': user.role}


@bp.get('/people')
def page():
    return render_template('profiles.html', user=current_user())


@bp.get('/api/people')
def people():
    viewer = current_user()
    return jsonify({'me': str(viewer.id), 'people': [identity(u) for u in visible_people(viewer).order_by(User.full_name)]})


@bp.get('/api/profiles/<user_id>')
def profile(user_id):
    viewer = current_user()
    target_id = viewer.id if user_id == 'me' else parse_uuid(user_id)
    target = visible_people(viewer).filter(User.id == target_id).first() or abort(404)
    projects = db.session.query(Project).join(ProjectMember).filter(ProjectMember.user_id == target.id)
    if viewer.role != 'admin':
        projects = projects.filter(Project.id.in_(member_projects(viewer)))
    projects = projects.order_by(Project.name).all()
    project_ids = [p.id for p in projects]
    query = db.session.query(Activity).filter(Activity.project_id.in_(project_ids))
    if viewer.role == 'field_worker':
        query = query.filter(Activity.submitted_by == viewer.id)
    if target.role == 'field_worker':
        query = query.filter(Activity.submitted_by == target.id)
    elif target.role == 'manager' and target.id != viewer.id:
        reviewed = select(ReviewEvent.activity_id).where(ReviewEvent.actor_id == target.id)
        query = query.filter(or_(Activity.reviewer_id == target.id, Activity.id.in_(reviewed)))
    elif target.role == 'admin':
        query = query.filter(False)
    days = request.args.get('days', '7')
    if days not in ('7', '30', 'all'):
        abort(400, description='Choose 7 days, 30 days, or all time.')
    now = datetime.now(timezone.utc)
    recent = now - timedelta(days=7)
    summary = {'total': query.count(), 'submitted_last_week': query.filter(Activity.received_at >= recent).count(),
               'by_status': dict(query.with_entities(Activity.status, func.count(Activity.id)).group_by(Activity.status).all())}
    if days != 'all':
        # Include recently reviewed older reports so returned work is not lost.
        cutoff = now - timedelta(days=int(days))
        query = query.filter(or_(Activity.received_at >= cutoff, Activity.updated_at >= cutoff))
    total_matching = query.count()
    records = []
    for activity, site, submitter in query.join(Site, Site.id == Activity.site_id).join(User, User.id == Activity.submitted_by).with_entities(Activity, Site, User).order_by(Activity.updated_at.desc(), Activity.id).limit(100):
        event = db.session.query(ReviewEvent).filter_by(activity_id=activity.id).order_by(ReviewEvent.revision.desc()).first()
        records.append({'id': str(activity.id), 'project_id': str(activity.project_id), 'site': site.name,
                        'submitted_by': submitter.full_name, 'status': activity.status,
                        'received_at': utc_iso(activity.received_at), 'updated_at': utc_iso(activity.updated_at),
                        'review_note': activity.review_note or '', 'last_action_by': event.actor_name if event else None})
    data = {**identity(target), 'projects': [{'id': str(p.id), 'name': p.name, 'project_type': p.project_type} for p in projects],
            'summary': summary, 'reports': records, 'matching_count': total_matching,
            'truncated': total_matching > len(records), 'viewer_role': viewer.role, 'is_self': viewer.id == target.id}
    if viewer.id == target.id or viewer.role == 'admin':
        data['email'] = target.email
    return jsonify(data)


@bp.patch('/api/profiles/me')
def update_profile():
    user = current_user()
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {'full_name'} or not isinstance(data['full_name'], str) or not 1 <= len(data['full_name'].strip()) <= 200:
        abort(400, description='Provide a name between 1 and 200 characters.')
    user.full_name = data['full_name'].strip()
    db.session.commit()
    return identity(user)
