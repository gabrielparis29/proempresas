
import os
from email.message import EmailMessage
from smtplib import SMTP

def send_email(to, subject, body):
    message = EmailMessage()
    message["From"] = os.environ["MAIL_FROM"]
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    with SMTP(os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"]), timeout=10) as smtp:
        smtp.send_message(message)


def smtp_reachable():
    """For the admin dashboard's service-status check -- just confirms the connection opens,
    sends nothing."""
    try:
        with SMTP(os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"]), timeout=5):
            pass
        return True
    except OSError:
        return False