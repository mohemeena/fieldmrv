"""Plain-text platform mail; never log messages, links or credentials."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from flask import current_app


def setting(key,default=None):return current_app.config.get(key,os.getenv(key,default))


def deliver(to,subject,text,message_id=None):
    callback=current_app.config.get('MAIL_SENDER')
    if callback:return callback(to,subject,text)
    if current_app.testing:raise RuntimeError('Test mail must use a mocked MAIL_SENDER.')
    host=setting('SMTP_HOST');sender=setting('SMTP_FROM')
    if not host or not sender:raise RuntimeError('Mail is not configured.')
    msg=EmailMessage();msg['From']=sender;msg['To']=to;msg['Subject']=subject;msg.set_content(text)
    if message_id:msg['Message-ID']=message_id
    implicit=str(setting('SMTP_SSL','false')).lower()=='true'
    factory=smtplib.SMTP_SSL if implicit else smtplib.SMTP
    with factory(host,int(setting('SMTP_PORT','465' if implicit else '587')),timeout=15) as smtp:
        if not implicit:smtp.starttls(context=ssl.create_default_context())
        if setting('SMTP_USERNAME'):smtp.login(setting('SMTP_USERNAME'),setting('SMTP_PASSWORD',''))
        smtp.send_message(msg)
