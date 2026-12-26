"""Rate limiting (slowapi) — stockage en mémoire.

Suffisant pour un déploiement mono-instance ; sur Vercel chaque instance
serverless a son propre compteur (protection best-effort, à remplacer par
un backend Redis si le trafic le justifie).
"""

import os

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address


def client_ip(request: Request) -> str:
    """Adresse du visiteur, et non celle du proxy.

    Vercel écrase cet en-tête à l'entrée : un client ne peut pas le falsifier.
    Hors Vercel il est ignoré, car rien ne garantit alors sa provenance.
    """
    if os.getenv("VERCEL"):
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip
    return get_remote_address(request)


limiter = Limiter(key_func=client_ip)
