"""Liveness stays cheap; readiness verifies the schema used by the application."""
import traceback
import uuid
from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError
from .extensions import db
from .models import User, Activity, ReviewFlag, UploadSession, Notification

bp = Blueprint('operations', __name__)


@bp.get('/ready')
def ready():
    try:
        for model in (User, Activity, ReviewFlag, UploadSession, Notification):
            db.session.query(model).limit(0).all()
        return {'status': 'ready'}
    except SQLAlchemyError:
        db.session.rollback()
        return {'status': 'unavailable'}, 503


def configure_monitoring(app):
    @app.before_request
    def identify_request():
        g.request_id = uuid.uuid4().hex

    @app.after_request
    def request_headers(response):
        response.headers['X-Request-ID'] = getattr(g, 'request_id', '')
        if not request.path.startswith('/static/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    def log_exception(info):
        # Exception messages/SQL parameters and URL paths can contain credentials,
        # reset tokens or farmer evidence. Log only type, ID and source locations.
        frames = ' > '.join(f'{frame.filename}:{frame.lineno}:{frame.name}' for frame in traceback.extract_tb(info[2]))
        app.logger.error('request_failed id=%s type=%s frames=%s', getattr(g, 'request_id', 'unknown'), info[0].__name__, frames)
    app.log_exception = log_exception

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return jsonify(error='Something went wrong. Your saved device data has not been cleared. Try again and share this reference with support.',
                       request_id=getattr(g, 'request_id', 'unknown')), 500
