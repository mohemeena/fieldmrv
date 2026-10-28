"""Private review inbox and optional, explicitly dispatched email notifications."""
import os
from datetime import datetime,timedelta,timezone
from flask import Blueprint,abort,jsonify,request,current_app
from sqlalchemy import update
from .extensions import db
from .auth import current_user
from .models import Activity,Notification,EmailOutbox,ProjectMember,User
from .routes import parse_uuid,membership
from .audit import utc_iso
from .mail import deliver,setting

bp=Blueprint('notifications',__name__)


def notify_review(activity,before):
    from .audit import snapshot
    if activity.status==before['status'] and (activity.review_note or '')==before['note'] and snapshot(activity)['flags']==before['flags']:return
    label={'approved':'accepted','rejected':'returned for corrections','flagged':'flagged for review','submitted':'in review'}[activity.status]
    note=Notification(user_id=activity.submitted_by,activity_id=activity.id,message=f'Your report is {label}. Open it to see review notes and issue flags.')
    db.session.add(note);db.session.flush()
    if str(setting('EMAIL_NOTIFICATIONS_ENABLED','false')).lower()=='true':
        db.session.add(EmailOutbox(notification_id=note.id,status='pending',attempts=0,next_attempt_at=datetime.now(timezone.utc)))


def visible(user):
    return db.session.query(Notification).join(Activity,Activity.id==Notification.activity_id).join(ProjectMember,
        (ProjectMember.project_id==Activity.project_id)&(ProjectMember.user_id==user.id)).filter(Notification.user_id==user.id)


@bp.get('/notifications')
def inbox():
    user=current_user();rows=visible(user).order_by(Notification.created_at.desc()).limit(100).all()
    return jsonify([{'id':str(n.id),'activity_id':str(n.activity_id),'message':n.message,'created_at':utc_iso(n.created_at),
        'read_at':utc_iso(n.read_at)} for n in rows]),{'Cache-Control':'no-store'}


@bp.patch('/notifications/<notification_id>')
def mark_read(notification_id):
    user=current_user();note=visible(user).filter(Notification.id==parse_uuid(notification_id)).first() or abort(404)
    data=request.get_json(silent=True)
    if data!={'read':True}:abort(400,description='Provide read: true.')
    if note.read_at is None:note.read_at=datetime.now(timezone.utc);db.session.commit()
    return {'id':str(note.id),'read_at':utc_iso(note.read_at)}


@bp.cli.command('send-mail')
def send_mail():
    """Dispatch enabled review emails; run periodically from a trusted worker."""
    if str(setting('EMAIL_NOTIFICATIONS_ENABLED','false')).lower()!='true':
        print('Review email delivery is disabled.');return
    now=datetime.now(timezone.utc);sent=0;failed=0
    rows=db.session.query(EmailOutbox).filter(EmailOutbox.status.in_(('pending','sending')),EmailOutbox.attempts<5,EmailOutbox.next_attempt_at<=now).order_by(EmailOutbox.next_attempt_at).limit(50).all()
    for row in rows:
        claimed=db.session.execute(update(EmailOutbox).where(EmailOutbox.id==row.id,EmailOutbox.status.in_(('pending','sending')),
            EmailOutbox.next_attempt_at<=now,EmailOutbox.attempts<5).values(status='sending',attempts=EmailOutbox.attempts+1,
            next_attempt_at=now+timedelta(minutes=10)).execution_options(synchronize_session=False))
        if claimed.rowcount!=1:db.session.rollback();continue
        db.session.commit()
        notification=db.session.get(Notification,row.notification_id);activity=db.session.get(Activity,notification.activity_id)
        owner=db.session.get(User,notification.user_id)
        if not owner or not owner.is_active or not db.session.get(ProjectMember,(activity.project_id,owner.id)):
            row.status='cancelled';db.session.commit();continue
        try:
            origin=setting('PUBLIC_BASE_URL','').rstrip('/')
            if not origin:raise RuntimeError('Public URL is not configured.')
            deliver(owner.email,'Your FieldMRV report has a review update',notification.message+'\n\n'+origin+'/field/reports?report='+str(activity.id),
                message_id=f'<fieldmrv-review-{row.id}@fieldmrv.local>')
        except (OSError,RuntimeError,ValueError):
            row.status='failed' if row.attempts>=5 else 'pending';failed+=1
        else:row.status='sent';row.sent_at=datetime.now(timezone.utc);sent+=1
        db.session.commit()
    print(f'Dispatched {sent} review emails; {failed} deliveries did not complete.')
