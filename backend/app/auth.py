import secrets
import uuid
from flask import Blueprint, abort, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from .extensions import db
from .models import User

bp = Blueprint('auth', __name__)
DUMMY_HASH = generate_password_hash('unused', method='pbkdf2:sha256')


def current_user():
    try:
        uid = uuid.UUID(session.get('user_id', ''))
    except (ValueError, TypeError):
        abort(401, description='Please log in.')
    user = db.session.get(User, uid)
    if not user or not user.is_active or session.get('auth_version',0)!=user.auth_version:
        session.clear()
        abort(401, description='Please log in.')
    return user


def require_role(user, role):
    if user.role != role:
        abort(403, description='Your account does not have permission for this action.')


def csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(32)
    return session['csrf_token']


@bp.app_context_processor
def template_auth():
    return {'csrf_token': csrf_token}


@bp.before_app_request
def protect_writes():
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        expected = session.get('csrf_token')
        supplied = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token')
        if not expected or not supplied or not secrets.compare_digest(expected, supplied):
            abort(403, description='Session expired. Refresh the page and try again.')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        from .rate_limits import protect
        protect('login',username)
        user = db.session.query(User).filter_by(username=username).first()
        # Check a real hash even for an unknown username to reduce timing differences.
        hashed = user.password_hash if user else DUMMY_HASH
        valid = check_password_hash(hashed, password)
        if user and valid and user.is_active:
            session.clear()
            session['user_id'] = str(user.id)
            session['auth_version'] = user.auth_version
            csrf_token()
            return redirect(url_for('home'))
        error = 'Incorrect username or password.'
    return render_template('login.html', error=error), 401 if error else 200


@bp.post('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))


@bp.get('/auth/me')
def me():
    user = current_user()
    return jsonify(id=str(user.id), username=user.username, full_name=user.full_name,
                   role=user.role, csrf_token=csrf_token(), resumable_uploads=True)
