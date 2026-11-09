"""Project-scoped review queues and actionable project setup checks."""
from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, abort
from sqlalchemy import exists, select
from sqlalchemy.orm import aliased
from .auth import current_user, require_role
from .extensions import db
from .models import Activity, ReviewFlag, Project, ProjectMember, User, Site
from .routes import parse_uuid, membership
from .evidence import requirements

bp = Blueprint('workflow', __name__)
QUEUE_NAMES = ('review', 'flagged', 'returned', 'resubmitted', 'unassigned', 'overdue')


def current_condition():
    newer = aliased(Activity)
    return ~exists(select(newer.id).where(newer.correction_of == Activity.id))


def queue_condition(name, now=None):
    if name not in QUEUE_NAMES:
        abort(400, description='Choose a valid review queue.')
    waiting = Activity.status.in_(('submitted', 'flagged'))
    if name == 'review': return waiting
    if name == 'returned': return Activity.status == 'rejected'
    if name == 'resubmitted': return waiting & Activity.correction_of.is_not(None)
    if name == 'unassigned': return waiting & Activity.reviewer_id.is_(None)
    if name == 'overdue':
        return waiting & (Activity.received_at <= (now or datetime.now(timezone.utc)) - timedelta(days=7))
    issues = exists(select(ReviewFlag.id).where(ReviewFlag.activity_id == Activity.id, ReviewFlag.status == 'open'))
    return waiting & issues


@bp.get('/projects/<project_id>/workflow')
def project_workflow(project_id):
    user = current_user(); require_role(user, 'manager')
    pid = parse_uuid(project_id); membership(pid, user, 'manager')
    project = db.session.get(Project, pid) or abort(404)
    query = db.session.query(Activity).filter(Activity.project_id == pid, current_condition())
    if request.args.get('site_id'):
        sid = parse_uuid(request.args['site_id'], 'site_id')
        site = db.session.get(Site, sid)
        if not site or site.project_id != pid: abort(404)
        query = query.filter(Activity.site_id == sid)
    now = datetime.now(timezone.utc)
    counts = {name: query.filter(queue_condition(name, now)).count() for name in QUEUE_NAMES}
    sites = db.session.query(Site).filter_by(project_id=pid).order_by(Site.name, Site.id).all()
    workers = db.session.query(ProjectMember).join(User, User.id == ProjectMember.user_id).filter(
        ProjectMember.project_id == pid, ProjectMember.role == 'field_worker', User.is_active.is_(True)).count()
    missing = [{'id': str(site.id), 'name': site.name} for site in sites if site.latitude is None or site.longitude is None]
    fields = requirements(project)['required_fields']
    return {'counts': counts, 'overdue_days': 7, 'scope': 'current_reports_at_selected_site',
            'setup': {'site_count': len(sites), 'unlocated_sites': missing, 'active_workers': workers,
                      'required_field_count': len(fields),
                      'ready': bool(sites and not missing and workers and fields)}}
