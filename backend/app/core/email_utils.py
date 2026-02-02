import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import settings


def send_verification_email(to_email: str, code: str) -> None:
    provider = settings.EMAIL_PROVIDER.lower()
    if provider == "resend":
        _send_with_resend(to_email, code)
        return
    if provider == "brevo":
        _send_with_brevo(to_email, code)
        return

    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD or not settings.SMTP_FROM:
        raise RuntimeError("SMTP is not configured")

    msg = EmailMessage()
    msg["Subject"] = "Reportini - Verification code"
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email
    msg.set_content(
        f"Your verification code is: {code}\n\n"
        f"This code expires in {settings.VERIFICATION_CODE_EXPIRE_MINUTES} minutes."
    )

    if settings.SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
        server.quit()
        return

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)


def _send_with_resend(to_email: str, code: str) -> None:
    if not settings.RESEND_API_KEY or not settings.RESEND_FROM:
        raise RuntimeError("Resend is not configured")

    payload = {
        "from": settings.RESEND_FROM,
        "to": [to_email],
        "subject": "Reportini - Verification code",
        "text": (
            f"Your verification code is: {code}\n\n"
            f"This code expires in {settings.VERIFICATION_CODE_EXPIRE_MINUTES} minutes."
        ),
    }
    headers = {
        "Authorization": f"Bearer {settings.RESEND_API_KEY}",
        "Content-Type": "application/json",
    }
    response = httpx.post("https://api.resend.com/emails", json=payload, headers=headers, timeout=10)
    if response.status_code >= 400:
        raise RuntimeError(f"Resend error: {response.status_code} {response.text}")


def _send_with_brevo(to_email: str, code: str) -> None:
    if not settings.BREVO_API_KEY or not settings.BREVO_FROM:
        raise RuntimeError("Brevo is not configured")

    payload = {
        "sender": {"email": settings.BREVO_FROM, "name": settings.BREVO_FROM_NAME},
        "to": [{"email": to_email}],
        "subject": "Reportini - Verification code",
        "textContent": (
            f"Your verification code is: {code}\n\n"
            f"This code expires in {settings.VERIFICATION_CODE_EXPIRE_MINUTES} minutes."
        ),
    }
    headers = {
        "api-key": settings.BREVO_API_KEY,
        "Content-Type": "application/json",
        "accept": "application/json",
    }
    response = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, headers=headers, timeout=10)
    if response.status_code >= 400:
        raise RuntimeError(f"Brevo error: {response.status_code} {response.text}")
