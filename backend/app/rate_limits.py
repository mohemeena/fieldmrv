"""Database-backed limits shared across application workers; raw identities are not stored."""
import hashlib
from datetime import datetime,timedelta,timezone
from flask import abort,current_app,request
from sqlalchemy import update,case
from sqlalchemy.exc import IntegrityError
from .extensions import db
from .models import RateBucket


def consume(scope,identity,limit,seconds=900):
    if not current_app.config.get('AUTH_RATE_LIMIT_ENABLED',True):return
    key=hashlib.sha256((scope+'|'+identity).encode()).hexdigest();now=datetime.now(timezone.utc)
    row=db.session.get(RateBucket,key)
    if row is None:
        db.session.add(RateBucket(key=key,count=1,expires_at=now+timedelta(seconds=seconds)))
        try:db.session.commit();return
        except IntegrityError:db.session.rollback()
    expired=RateBucket.expires_at<=now
    result=db.session.execute(update(RateBucket).where(RateBucket.key==key,(RateBucket.count<limit)|expired).values(
        count=case((expired,1),else_=RateBucket.count+1),expires_at=case((expired,now+timedelta(seconds=seconds)),else_=RateBucket.expires_at)).execution_options(synchronize_session=False))
    if result.rowcount!=1:db.session.rollback();abort(429,description='Too many attempts. Wait 15 minutes and try again.')
    db.session.commit()


def protect(scope,identity,identity_limit=10):
    consume(scope+'-ip',request.remote_addr or 'unknown',60)
    consume(scope+'-account',identity.strip().lower(),identity_limit)
