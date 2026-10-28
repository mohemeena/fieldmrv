"""Review snapshots are appended in the same transaction as each change."""
from datetime import timezone
from .extensions import db
from .models import ReviewEvent, ReviewFlag


def utc_iso(value):
    return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value).isoformat() if value else None


def flag_json(f):
    return {'evidence_refs': f.evidence_refs or [], 'id': str(f.id), 'rule_code': f.rule_code, 'severity': f.severity, 'message': f.message,
            'status': f.status, 'source': f.source, 'created_by': str(f.created_by) if f.created_by else None,
            'created_at': utc_iso(f.created_at),
            'resolved_by': str(f.resolved_by) if f.resolved_by else None,
            'resolved_at': utc_iso(f.resolved_at),
            'resolution_note': f.resolution_note or ''}


def snapshot(activity):
    db.session.flush()
    return {'status': activity.status, 'reviewer_id': str(activity.reviewer_id) if activity.reviewer_id else None,
            'note': activity.review_note or '', 'flags': [flag_json(f) for f in db.session.query(ReviewFlag).filter_by(activity_id=activity.id).order_by(ReviewFlag.created_at, ReviewFlag.id).all()]}


def record_event(activity, actor, action, before=None, **extra):
    after = snapshot(activity)
    db.session.add(ReviewEvent(activity_id=activity.id, revision=activity.review_revision, actor_id=actor.id,
        actor_name=actor.full_name, action=action, details={'before': before, 'after': after, **extra}))


def history_json(activity):
    return [{'id': str(e.id), 'revision': e.revision, 'actor': e.actor_name, 'actor_id': str(e.actor_id),
             'action': e.action, 'created_at': utc_iso(e.created_at), 'details': e.details}
            for e in db.session.query(ReviewEvent).filter_by(activity_id=activity.id).order_by(ReviewEvent.revision).all()]
