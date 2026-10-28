"""Short-lived, single-use password recovery with session invalidation."""
import hashlib,secrets
from datetime import datetime,timedelta,timezone
from flask import Blueprint,render_template,request,redirect,url_for,session,current_app
from sqlalchemy import func,update
from werkzeug.security import generate_password_hash
from .extensions import db
from .models import User,PasswordReset
from .rate_limits import protect
from .mail import deliver,setting

bp=Blueprint('recovery',__name__)
GENERIC='If an active account matches that email, a password reset link will be sent. Check your inbox and spam folder.'


@bp.route('/forgot-password',methods=['GET','POST'])
def forgot():
    message=None
    if request.method=='POST':
        email=request.form.get('email','').strip().lower()
        protect('password-reset',email,5)
        user=db.session.query(User).filter(func.lower(User.email)==email,User.is_active.is_(True)).first()
        if user and len(email)<=254:
            token=secrets.token_urlsafe(32)
            row=PasswordReset(user_id=user.id,token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(minutes=30))
            db.session.add(row);db.session.commit()
            origin=setting('PUBLIC_BASE_URL',request.url_root.rstrip('/')).rstrip('/')
            try:deliver(user.email,'Reset your FieldMRV password',f'Use this link within 30 minutes to choose a new password:\n\n{origin}/reset-password/{token}\n\nIf you did not request this, ignore this message.')
            except (OSError,RuntimeError,ValueError):
                db.session.delete(row);db.session.commit()
                current_app.logger.warning('Password reset delivery did not complete.')
        message=GENERIC
    return render_template('recovery.html',message=message,reset=False)


@bp.route('/reset-password/<token>',methods=['GET','POST'])
def reset(token):
    now=datetime.now(timezone.utc)
    row=db.session.query(PasswordReset).filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
    expiry=(row.expires_at.replace(tzinfo=timezone.utc) if row and row.expires_at.tzinfo is None else row.expires_at) if row else None
    user=db.session.get(User,row.user_id) if row else None
    if not row or row.used_at or expiry<=now or not user or not user.is_active:
        return render_template('recovery.html',reset=False,message='This reset link has expired or has already been used.'),410
    error=None
    if request.method=='POST':
        protect('reset-token',str(row.id),10)
        password=request.form.get('password','')
        if not 10<=len(password)<=200 or password!=request.form.get('confirmation'):
            error='Use 10 to 200 characters and enter the same password twice.'
        else:
            claimed=db.session.execute(update(PasswordReset).where(PasswordReset.id==row.id,PasswordReset.used_at.is_(None),PasswordReset.expires_at>now).values(used_at=now).execution_options(synchronize_session=False))
            if claimed.rowcount!=1:db.session.rollback();return render_template('recovery.html',reset=False,message='This link was already used.'),409
            previous=user.auth_version
            changed=db.session.execute(update(User).where(User.id==user.id,User.auth_version==previous).values(
                password_hash=generate_password_hash(password,method='pbkdf2:sha256'),auth_version=previous+1))
            if changed.rowcount!=1:db.session.rollback();return render_template('recovery.html',reset=False,message='Account changed. Request a fresh reset link.'),409
            db.session.execute(update(PasswordReset).where(PasswordReset.user_id==user.id,PasswordReset.used_at.is_(None)).values(used_at=now))
            db.session.commit();session.clear();return redirect(url_for('auth.login'))
    return render_template('recovery.html',reset=True,error=error),400 if error else 200
