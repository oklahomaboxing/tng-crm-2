"""Shared outbound delivery. An enabled Microsoft mailbox never falls back to Resend."""
import os
import uuid
import resend
from app.database import SessionLocal
from app.mail.microsoft365 import selected_provider, send_welcome


def email_configured():
    with SessionLocal() as db:
        return selected_provider(db) == 'microsoft365' or bool(os.getenv('RESEND_API_KEY'))


def send_email(payload, options=None):
    with SessionLocal() as db:
        if selected_provider(db) == 'microsoft365':
            key = (options or {}).get('idempotency_key') or 'outbound-' + str(uuid.uuid4())
            return send_welcome(db, payload, key)
    resend.api_key = os.getenv('RESEND_API_KEY')
    if options is None:
        return resend.Emails.send(payload)
    return resend.Emails.send(payload, options=options)
