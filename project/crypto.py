"""Cifrado simétrico para las contraseñas de las instancias enroladas (Fernet/AES)."""
import base64
import hashlib

from cryptography.fernet import Fernet
from django.conf import settings


def _fernet():
    key = getattr(settings, 'INSTANCE_ENCRYPTION_KEY', None)
    if not key:
        # Por defecto se deriva de SECRET_KEY. Lo ideal es definir INSTANCE_ENCRYPTION_KEY aparte.
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
    return Fernet(key)


def encrypt(texto):
    return _fernet().encrypt(texto.encode()).decode() if texto else ''


def decrypt(token):
    return _fernet().decrypt(token.encode()).decode() if token else ''
