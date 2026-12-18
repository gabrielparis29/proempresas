import json
import os
import smtplib
import urllib.request
from email.message import EmailMessage

# Render's free plan blocks outbound SMTP entirely (ports 25/465/587), so production email goes
# through Resend's HTTPS API instead (set via RESEND_API_KEY). Local dev keeps using Mailpit over
# plain SMTP, so both paths stay here rather than dropping local email capture.

# Resend sits behind Cloudflare, which fingerprints and blocks urllib's default User-Agent
# ("Python-urllib/3.x") as a bot (error 1010) -- any non-default value avoids it.
_USER_AGENT = "proempresas-backend/1.0"


def send_email(to, subject, body):
    if "RESEND_API_KEY" in os.environ:
        _send_via_resend(to, subject, body)
    else:
        _send_via_smtp(to, subject, body)


def _send_via_resend(to, subject, body):
    request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(
            {"from": os.environ["MAIL_FROM"], "to": [to], "subject": subject, "text": body}
        ).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['RESEND_API_KEY']}",
            "Content-Type": "application/json",
            "User-Agent": _USER_AGENT,
        },
    )
    urllib.request.urlopen(request, timeout=10).close()


def _send_via_smtp(to, subject, body):
    message = EmailMessage()
    message["From"] = os.environ["MAIL_FROM"]
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"]), timeout=10) as smtp:
        smtp.send_message(message)


def email_service_reachable():
    """For the admin dashboard's service-status check -- confirms the email backend is reachable,
    sends nothing."""
    if "RESEND_API_KEY" in os.environ:
        request = urllib.request.Request(
            "https://api.resend.com/domains",
            headers={
                "Authorization": f"Bearer {os.environ['RESEND_API_KEY']}",
                "User-Agent": _USER_AGENT,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status == 200
        except OSError:
            return False
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"]), timeout=5):
            pass
        return True
    except OSError:
        return False
