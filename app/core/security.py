"""Vérification des JWT émis par Supabase Auth.

Deux modes, selon la configuration du projet Supabase :
- SUPABASE_JWT_SECRET renseigné => signature HS256 (secret partagé "legacy") ;
- sinon => clés asymétriques (RS256/ES256) récupérées sur le endpoint JWKS
  du projet, avec cache géré par PyJWKClient.
"""

import time
from functools import lru_cache

import jwt
from fastapi import HTTPException, status
from jwt import PyJWKClient, PyJWKClientConnectionError

from app.core.config import get_settings

_ASYMMETRIC_ALGORITHMS = ["RS256", "ES256"]
_AUDIENCE = "authenticated"

# Un lien reçu par email ouvre une session marquée « otp » (ou « recovery »
# selon la version de Supabase) ; une connexion classique est marquée « password ».
_EMAIL_LINK_METHODS = {"otp", "recovery"}
_EMAIL_LINK_MAX_AGE_SECONDS = 3600


@lru_cache
def _jwks_client() -> PyJWKClient:
    settings = get_settings()
    return PyJWKClient(
        f"{settings.supabase_url}/auth/v1/.well-known/jwks.json",
        cache_keys=True,
    )


def verify_supabase_jwt(token: str) -> dict:
    """Retourne les claims du token, ou lève 401 si invalide/expiré."""
    settings = get_settings()
    try:
        if settings.supabase_jwt_secret:
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=_AUDIENCE,
            )
        signing_key = _jwks_client().get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=_ASYMMETRIC_ALGORITHMS,
            audience=_AUDIENCE,
        )
    except PyJWKClientConnectionError:
        # Panne passagère : un 401 déconnecterait l'utilisateur à tort.
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Service momentanément indisponible")
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalide ou expirée",
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_email_link_jwt(token: str) -> dict:
    """Comme `verify_supabase_jwt`, mais n'accepte qu'un lien email récent.

    Sans ce contrôle, un simple token de session volé suffirait à remplacer le
    mot de passe sans connaître l'ancien.
    """
    claims = verify_supabase_jwt(token)
    oldest = time.time() - _EMAIL_LINK_MAX_AGE_SECONDS
    for entry in claims.get("amr") or []:
        if entry.get("method") in _EMAIL_LINK_METHODS and entry.get("timestamp", 0) >= oldest:
            return claims
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Lien invalide ou expiré, redemandez un email")
