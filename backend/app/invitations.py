"""Single-use invitation links. Only token hashes are persisted."""
import hashlib
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from datetime import datetime, timezone, timedelta
from flask import Blueprint, current_app, request, abort, render_template, redirect, url_for
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash
from .auth import current_user, require_role
from .extensions import db
from .models import Invitation, User, Project, ProjectMember
from .routes import parse_uuid

bp = Blueprint('invitations', __name__)


def setting(key, default=None):
    return current_app.config.get(key, os.getenv(key, default))


def send_email(email, link):
    sender = current_app.config.get('INVITATION_MAIL_SENDER')
    if sender:
        sender(email, link)
        return
    host, origin = setting('SMTP_HOST'), setting('PUBLIC_BASE_URL')
    if not host or not origin or not setting('SMTP_FROM'):
        raise RuntimeError('Configure SMTP_HOST, SMTP_FROM and PUBLIC_BASE_URL before sending invitations.')
    msg = EmailMessage()
    msg['Subject'] = 'You are invited to FieldMRV'
    msg['From'] = setting('SMTP_FROM'); msg['To'] = email
    msg.set_content(f'You have been invited to FieldMRV. Create your account using this link within 7 days:\n\n{link}\n\nThis link can be used once.')
    use_ssl = str(setting('SMTP_SSL', 'false')).lower() == 'true'
    factory = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    with factory(host, int(setting('SMTP_PORT', '465' if use_ssl else '587')), timeout=15) as smtp:
        if not use_ssl:
            smtp.starttls(context=ssl.create_default_context())
        if setting('SMTP_USERNAME'):
            smtp.login(setting('SMTP_USERNAME'), setting('SMTP_PASSWORD', ''))
        smtp.send_message(msg)


@bp.post('/admin/invitations')
def invite():
    admin = current_user(); require_role(admin, 'admin')
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description='Send a JSON object.')
    emails, role = data.get('emails'), data.get('role', 'field_worker')
    if not isinstance(emails, list) or not 1 <= len(emails) <= 100 or role not in ('field_worker', 'manager', 'admin'):
        abort(400, description='Provide 1 to 100 email addresses and a valid role.')
    if any(not isinstance(e, str) or len(e) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', e.strip()) for e in emails):
        abort(400, description='Enter valid email addresses.')
    raw_projects = data.get('project_ids', [])
    if not isinstance(raw_projects, list) or len(raw_projects) > 100 or role == 'admin' and raw_projects:
        abort(400, description='Provide project IDs for workers or managers only.')
    projects = list(dict.fromkeys(str(parse_uuid(p)) for p in raw_projects))
    for p in projects:
        db.session.get(Project, parse_uuid(p)) or abort(404)
    if not current_app.config.get('INVITATION_MAIL_SENDER') and not all(setting(k) for k in ('SMTP_HOST', 'SMTP_FROM', 'PUBLIC_BASE_URL')):
        abort(400, description='Email delivery is not configured. Set SMTP_HOST, SMTP_FROM and PUBLIC_BASE_URL.')
    results = []
    for email in dict.fromkeys(e.strip().lower() for e in emails):
        if db.session.query(User).filter(func.lower(User.email) == email).first():
            results.append({'email': email, 'status': 'already_registered'}); continue
        token = secrets.token_urlsafe(32)
        invitation = Invitation(email=email, role=role, project_ids=projects, token_hash=hashlib.sha256(token.encode()).hexdigest(),
                                expires_at=datetime.now(timezone.utc) + timedelta(days=7), created_by=admin.id)
        db.session.add(invitation); db.session.commit()
        origin = setting('PUBLIC_BASE_URL', request.url_root.rstrip('/')).rstrip('/')
        try:
            send_email(email, origin + url_for('invitations.signup', token=token))
        except (OSError, smtplib.SMTPException, RuntimeError):
            db.session.delete(invitation); db.session.commit()
            results.append({'email': email, 'status': 'delivery_failed'})
        else:
            results.append({'email': email, 'status': 'sent'})
    return {'results': results}


@bp.route('/signup/<token>', methods=['GET', 'POST'])
def signup(token):
    now = datetime.now(timezone.utc)
    invitation = db.session.query(Invitation).filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
    if not invitation or invitation.accepted_at or invitation.expires_at.replace(tzinfo=timezone.utc) <= now:
        return render_template('signup.html', invitation=None, error='This invitation has expired or has already been used.'), 410
    error = None
    if request.method == 'POST':
        name = request.form.get('full_name', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not name or len(name) > 200 or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', username) or not 10 <= len(password) <= 200:
            error = 'Enter your name, a valid username, and a password with 10 to 200 characters.'
        elif db.session.query(User).filter((func.lower(User.username) == username.lower()) | (func.lower(User.email) == invitation.email)).first():
            error = 'That username or email is already registered.'
        else:
            claimed = db.session.execute(update(Invitation).where(Invitation.id == invitation.id, Invitation.accepted_at.is_(None), Invitation.expires_at > now).values(accepted_at=now).execution_options(synchronize_session=False))
            if claimed.rowcount != 1:
                db.session.rollback(); abort(409, description='This invitation has already been used.')
            user = User(email=invitation.email, full_name=name, username=username, role=invitation.role,
                        password_hash=generate_password_hash(password, method='pbkdf2:sha256'))
            db.session.add(user)
            try:
                db.session.flush()
                for pid in invitation.project_ids:
                    if db.session.get(Project, parse_uuid(pid)):
                        db.session.add(ProjectMember(project_id=parse_uuid(pid), user_id=user.id, role=user.role))
                db.session.commit()
            except IntegrityError:
                db.session.rollback(); error = 'That username or email is already registered.'
            else:
                return redirect(url_for('auth.login'))
    return render_template('signup.html', invitation=invitation, error=error), 400 if error else 200
