"""Outgoing email over SMTP (Gmail, Resend, Brevo... any provider)."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

import certifi

from app.core.config import settings


def email_enabled() -> bool:
    return bool(settings.smtp_host and settings.email_from)


def send_email(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    context = ssl.create_default_context(cafile=certifi.where())
    # Port 465 is TLS from the start; other ports upgrade with STARTTLS.
    if settings.smtp_port == 465:
        server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=10, context=context)
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10)
    with server:
        if settings.smtp_port != 465:
            server.starttls(context=context)
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)
