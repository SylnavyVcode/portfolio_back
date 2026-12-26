"""Alerte par email quand un compte est ouvert depuis un nouvel appareil.

Le front envoie un identifiant aléatoire propre à chaque navigateur. On n'en
garde qu'une empreinte, dans `app_metadata` du compte : modifiable par le back
seulement, et sans table supplémentaire.
"""

import hashlib
import logging

from app.db.supabase_client import get_service_client
from app.services import email_service

logger = logging.getLogger(__name__)

KNOWN_DEVICES_KEY = "known_devices"
MAX_KNOWN_DEVICES = 10


def _fingerprint(user_id: str, device_id: str) -> str:
    return hashlib.sha256(f"{user_id}:{device_id}".encode()).hexdigest()[:16]


def check_device(user, device_id: str | None, user_agent: str) -> None:
    """Enregistre l'appareil et prévient le titulaire s'il est inconnu.

    Le tout premier appareil d'un compte est enregistré sans alerte. Une erreur
    ici ne bloque jamais la connexion.
    """
    try:
        known = (user.app_metadata or {}).get(KNOWN_DEVICES_KEY) or []
        fingerprint = _fingerprint(user.id, device_id) if device_id else None
        if fingerprint in known:
            return
        if fingerprint:
            devices = [*known, fingerprint][-MAX_KNOWN_DEVICES:]
            get_service_client().auth.admin.update_user_by_id(
                user.id, {"app_metadata": {KNOWN_DEVICES_KEY: devices}}
            )
        if known:
            email_service.send_new_login(user.email or "", user_agent)
    except Exception:
        logger.exception("Vérification de l'appareil impossible (utilisateur %s)", user.id)
