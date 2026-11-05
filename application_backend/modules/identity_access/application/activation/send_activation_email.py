import hashlib
import os
import secrets

from mailer import send_email
from modules.identity_access.infrastructure.activation_tokens import find_pending_user, save_activation_token


def send_activation_email(job):
    user = find_pending_user(job["user_id"])
    if user is None:
        return
    
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    save_activation_token(job["user_id"], token_hash)
    
    link = f"{os.environ['APP_BASE_URL']}/activate#token={token}"
    body = f"Hola {user['name']},\n\nPor favor activa tu cuenta haciendo clic en el siguiente enlace:\n{link}\n\nEste enlace expirará en 72 horas."
    send_email(user["email"], "Activa tu cuenta de ProEmpresas", body)