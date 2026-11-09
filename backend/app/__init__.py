import os
import secrets
import click
from flask import Flask, jsonify, render_template, redirect, url_for, session, request, abort
from dotenv import load_dotenv
from .extensions import db, migrate


def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
        "DATABASE_URL", "postgresql+psycopg://fieldmrv:fieldmrv@localhost:5432/fieldmrv"
    )
    configured_secret = os.getenv("SECRET_KEY")
    app.config["SECRET_KEY"] = configured_secret if configured_secret not in (None, "", "dev", "change-me") else secrets.token_hex(32)
    app.config.update(MAX_CONTENT_LENGTH=112 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    if config:
        app.config.update(config)

    # Hosted providers commonly supply a generic PostgreSQL URL. Select the
    # psycopg 3 driver installed by this application's requirements explicitly.
    from sqlalchemy.engine import make_url
    database_url = make_url(app.config['SQLALCHEMY_DATABASE_URI'])
    if database_url.drivername in ('postgres', 'postgresql'):
        app.config['SQLALCHEMY_DATABASE_URI'] = database_url.set(drivername='postgresql+psycopg')

    app.config['AUTH_RATE_LIMIT_ENABLED']=os.getenv('AUTH_RATE_LIMIT_ENABLED','true').lower()=='true' if not config or 'AUTH_RATE_LIMIT_ENABLED' not in config else config['AUTH_RATE_LIMIT_ENABLED']
    app.config['SESSION_COOKIE_SECURE']=os.getenv('SESSION_COOKIE_SECURE','false').lower()=='true' if not config or 'SESSION_COOKIE_SECURE' not in config else config['SESSION_COOKIE_SECURE']
    if os.getenv('PRODUCTION','false').lower()=='true' and (not configured_secret or configured_secret in ('dev','change-me') or configured_secret.startswith('replace-') or len(configured_secret)<32):
        raise RuntimeError('Production requires a stable SECRET_KEY with at least 32 characters.')
    if os.getenv('TRUST_PROXY','false').lower()=='true':
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app=ProxyFix(app.wsgi_app,x_for=1,x_proto=1,x_host=0,x_port=0,x_prefix=0)
    allowed_hosts={host.strip() for host in os.getenv('ALLOWED_HOSTS','').split(',') if host.strip()}
    if os.getenv('PRODUCTION','false').lower()=='true':
        if not allowed_hosts or not os.getenv('PUBLIC_BASE_URL','').startswith('https://') or not app.config['SESSION_COOKIE_SECURE']:
            raise RuntimeError('Production requires ALLOWED_HOSTS, an HTTPS PUBLIC_BASE_URL, and SESSION_COOKIE_SECURE=true.')
    @app.before_request
    def validate_host():
        if allowed_hosts and request.host.partition(':')[0] not in allowed_hosts:
            abort(400,description='Unrecognized request host.')
    @app.after_request
    def response_headers(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer' if request.path.startswith(('/reset-password/','/signup/')) else 'same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://tile.openstreetmap.org; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
        if app.config['SESSION_COOKIE_SECURE']:response.headers['Strict-Transport-Security']='max-age=31536000'
        return response
    from .translations import register as register_translations
    register_translations(app)
    db.init_app(app)
    migrate.init_app(app, db)
    from .operations import bp as operations_bp, configure_monitoring
    configure_monitoring(app)
    app.register_blueprint(operations_bp)

    from .exports import bp as exports_bp
    app.register_blueprint(exports_bp)
    from .profiles import bp as profiles_bp
    app.register_blueprint(profiles_bp)
    from .ai_reviewer import bp as ai_bp
    app.register_blueprint(ai_bp)
    from .uploads import bp as uploads_bp
    app.register_blueprint(uploads_bp)
    from .recovery import bp as recovery_bp
    app.register_blueprint(recovery_bp)
    from .notifications import bp as notifications_bp
    app.register_blueprint(notifications_bp)
    from .reviews import bp as reviews_bp
    app.register_blueprint(reviews_bp)
    from .invitations import bp as invitations_bp
    app.register_blueprint(invitations_bp)
    from . import models  # noqa: F401
    from .routes import bp
    app.register_blueprint(bp)
    from .workflow import bp as workflow_bp
    app.register_blueprint(workflow_bp)
    from .drafts import bp as drafts_bp
    app.register_blueprint(drafts_bp)

    from .auth import bp as auth_bp, current_user, require_role
    app.register_blueprint(auth_bp)
    from .admin import bp as admin_bp
    app.register_blueprint(admin_bp)

    @app.get("/sw.js")
    def service_worker():
        return app.send_static_file("sw.js"), {"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"}

    @app.get("/")
    def home():
        if not session.get("user_id"):
            return redirect(url_for("auth.login"))
        user = current_user()
        destinations = {"admin": "admin.dashboard", "manager": "manager", "field_worker": "field_form"}
        return redirect(url_for(destinations[user.role]))

    @app.get("/field")
    def field_form():
        if not session.get("user_id"):
            return redirect(url_for("auth.login"))
        user = current_user()
        require_role(user, "field_worker")
        return render_template("index.html", user=user)

    @app.get('/field/reports')
    def worker_reports():
        if not session.get('user_id'):
            return redirect(url_for('auth.login'))
        user = current_user()
        require_role(user, 'field_worker')
        return render_template('history.html', user=user)

    @app.get("/manager")
    def manager():
        if not session.get("user_id"):
            return redirect(url_for("auth.login"))
        user = current_user()
        require_role(user, "manager")
        return render_template("manager.html", user=user)

    @app.errorhandler(410)
    @app.errorhandler(429)
    @app.errorhandler(413)
    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(409)
    @app.errorhandler(403)
    def auth_error(error):
        return jsonify(error=error.description), error.code

    @app.errorhandler(404)
    def not_found(_):
        return jsonify(error="not found"), 404

    @app.cli.command('create-admin')
    @click.option('--email',prompt=True)
    @click.option('--username',prompt=True)
    @click.option('--full-name',prompt=True)
    @click.password_option()
    def create_admin(email,username,full_name,password):
        from .models import User
        from sqlalchemy import func
        from werkzeug.security import generate_password_hash
        import re
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254 or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',username) or not full_name.strip() or len(full_name)>200 or not 10<=len(password)<=200:
            raise click.ClickException('Provide a valid email, username, name, and a 10-200 character password.')
        if db.session.query(User).filter((func.lower(User.email)==email.lower())|(func.lower(User.username)==username.lower())).first():
            raise click.ClickException('That email or username is already registered. Existing accounts were not changed.')
        db.session.add(User(email=email.strip().lower(),username=username,full_name=full_name.strip(),role='admin',password_hash=generate_password_hash(password,method='pbkdf2:sha256')))
        db.session.commit();click.echo('Administrator created.')

    @app.cli.command("seed")
    def seed():
        """Create a demo manager + field worker + project."""
        if os.getenv("PRODUCTION","false").lower()=="true":raise click.ClickException("Demo seeding is disabled in production. Use create-admin.")
        from .models import User, Project, ProjectMember, Site
        from werkzeug.security import generate_password_hash
        accounts = []
        for email, username, name, role, password in [
            ("manager@example.com", "projectmanager1", "Demo Manager", "manager", "Manager123!"),
            ("worker@example.com", "farmer1", "Demo Farmer", "field_worker", "Farmer123!"),
            ("admin@example.com", "admin1", "Demo Admin", "admin", "Admin12345!")]:
            user = db.session.query(User).filter_by(email=email).first()
            if not user:
                user = User(email=email, full_name=name)
                db.session.add(user)
            user.username = username
            user.role = role
            if user.password_hash in (None, "x"):
                user.password_hash = generate_password_hash(password, method="pbkdf2:sha256")
            accounts.append(user)
        db.session.flush()
        m, w, admin = accounts
        p = db.session.query(Project).filter_by(created_by=m.id, name="Demo Biochar Project").first()
        if not p:
            p = Project(name="Demo Biochar Project", created_by=m.id, evidence_config={
                "required_fields": ["production_date", "feedstock", "method", "quantity_kg"], "min_photos": 2})
            db.session.add(p)
            db.session.flush()
        for user, role in [(m, "manager"), (w, "field_worker")]:
            member = db.session.get(ProjectMember, (p.id, user.id))
            if not member:
                db.session.add(ProjectMember(project_id=p.id, user_id=user.id, role=role))
        if not db.session.query(Site).filter_by(project_id=p.id).first():
            db.session.add(Site(project_id=p.id, name="Site A", latitude=40.35, longitude=-74.66))
        for project_type, name in [('forestry', 'Demo Forestry Project'), ('soil_carbon', 'Demo Soil Carbon Project'), ('cookstoves', 'Demo Cookstoves Project')]:
            extra = db.session.query(Project).filter_by(created_by=m.id, name=name).first()
            if not extra:
                extra = Project(name=name, project_type=project_type, created_by=m.id)
                db.session.add(extra); db.session.flush()
            for account, role in [(m, 'manager'), (w, 'field_worker')]:
                if not db.session.get(ProjectMember, (extra.id, account.id)):
                    db.session.add(ProjectMember(project_id=extra.id, user_id=account.id, role=role))
            if not db.session.query(Site).filter_by(project_id=extra.id).first():
                db.session.add(Site(project_id=extra.id, name='Site A'))
        db.session.commit()
        print("Demo accounts ready: projectmanager1, farmer1, admin1. Passwords are not displayed.")
        print("Existing activities preserved. Project:", p.id)

    return app
