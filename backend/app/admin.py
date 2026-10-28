"""Account and project access management, restricted to active administrators."""
import re
from flask import Blueprint, abort, jsonify, request, render_template, redirect, session, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash
from .auth import current_user, require_role
from .extensions import db
from .models import User, Project, ProjectMember, Site
from .routes import parse_uuid, project_json
from .evidence import validate_config

bp = Blueprint('admin', __name__, url_prefix='/admin')


@bp.before_request
def admin_only():
    if request.path == '/admin' and not session.get('user_id'):
        return redirect(url_for('auth.login'))
    require_role(current_user(), 'admin')


def body():
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        abort(400, description='Send a JSON object.')
    return value


def required_text(data, name, maximum=200):
    value = data.get(name)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        abort(400, description=f'{name} is required and must be at most {maximum} characters.')
    return value.strip()


def user_json(user):
    return {'id': str(user.id), 'username': user.username, 'email': user.email,
            'full_name': user.full_name, 'role': user.role, 'is_active': user.is_active}


def commit():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, description='That username or email is already in use, or the assignment changed. Refresh and try again.')


@bp.get('')
def dashboard():
    return render_template('admin.html', user=current_user())


@bp.get('/users')
def list_users():
    return jsonify([user_json(u) for u in db.session.query(User).order_by(User.full_name).all()])


@bp.post('/users')
def create_user():
    data = body()
    username = required_text(data, 'username', 64)
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', username):
        abort(400, description='Username may contain letters, numbers, underscores, dots, and hyphens.')
    email = required_text(data, 'email', 254).lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        abort(400, description='Enter a valid email address.')
    full_name = required_text(data, 'full_name')
    role = data.get('role')
    if role not in ('admin', 'manager', 'field_worker'):
        abort(400, description='Choose a valid account role.')
    password = data.get('password')
    if not isinstance(password, str) or not 10 <= len(password) <= 200:
        abort(400, description='Password must contain 10 to 200 characters.')
    existing = db.session.query(User).filter(
        (func.lower(User.username) == username.lower()) | (func.lower(User.email) == email)).first()
    if existing:
        abort(409, description='That username or email is already in use.')
    user = User(username=username, email=email, full_name=full_name, role=role,
                password_hash=generate_password_hash(password, method='pbkdf2:sha256'))
    db.session.add(user)
    commit()
    return user_json(user), 201


@bp.patch('/users/<user_id>')
def update_activation(user_id):
    data = body()
    if set(data) != {'is_active'} or type(data['is_active']) is not bool:
        abort(400, description='Provide only is_active as true or false.')
    user = db.session.get(User, parse_uuid(user_id)) or abort(404)
    if user.id == current_user().id and not data['is_active']:
        abort(400, description='You cannot deactivate your own admin account.')
    user.is_active = data['is_active']
    commit()
    return user_json(user)


@bp.get('/projects')
def list_projects():
    return jsonify([project_json(p) for p in db.session.query(Project).order_by(Project.created_at).all()])


@bp.post('/projects')
def create_project():
    data = body()
    name = required_text(data, 'name')
    description = data.get('description', '')
    if not isinstance(description, str) or len(description) > 4000:
        abort(400, description='Description must be at most 4000 characters.')
    site_name = data.get('site_name', '')
    if not isinstance(site_name, str) or len(site_name.strip()) > 200:
        abort(400, description='Site name must be at most 200 characters.')
    project_type = data.get("project_type", "biochar")
    validate_config(project_type, data.get("evidence_config", {}))
    project = Project(name=name, project_type=project_type, evidence_config=data.get("evidence_config", {}), description=description.strip(), created_by=current_user().id)
    db.session.add(project)
    db.session.flush()
    if site_name.strip():
        db.session.add(Site(project_id=project.id, name=site_name.strip()))
    commit()
    return project_json(project), 201


@bp.get('/projects/<project_id>/members')
def list_members(project_id):
    pid = parse_uuid(project_id)
    db.session.get(Project, pid) or abort(404)
    rows = db.session.query(ProjectMember, User).join(User, User.id == ProjectMember.user_id).filter(ProjectMember.project_id == pid).order_by(User.full_name).all()
    return jsonify([{**user_json(user), 'project_role': member.role} for member, user in rows])


@bp.put('/projects/<project_id>/members/<user_id>')
def assign_member(project_id, user_id):
    pid, uid = parse_uuid(project_id), parse_uuid(user_id)
    db.session.get(Project, pid) or abort(404)
    user = db.session.get(User, uid) or abort(404)
    if not user.is_active or user.role == 'admin':
        abort(400, description='Assign an active manager or field worker.')
    # Project access always matches the account role, never a client-supplied role.
    member = db.session.get(ProjectMember, (pid, uid))
    if not member:
        member = ProjectMember(project_id=pid, user_id=uid, role=user.role)
        db.session.add(member)
    else:
        member.role = user.role
    commit()
    return {**user_json(user), 'project_role': member.role}


@bp.delete('/projects/<project_id>/members/<user_id>')
def remove_member(project_id, user_id):
    pid, uid = parse_uuid(project_id), parse_uuid(user_id)
    db.session.get(Project, pid) or abort(404)
    member = db.session.get(ProjectMember, (pid, uid)) or abort(404)
    db.session.delete(member)
    commit()
    return '', 204
