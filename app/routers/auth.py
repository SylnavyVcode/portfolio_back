import logging
import secrets
from contextlib import suppress
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status

from supabase_auth.errors import AuthError, AuthRetryableError

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.security import verify_email_link_jwt
from app.db.supabase_client import get_service_client, new_anon_client
from app.services import account_security, email_service
from app.dependencies import CurrentUser, get_current_user
from app.schemas.auth import (
    AvatarUpdateRequest,
    ChangeEmailRequest,
    ChangeEmailResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MeResponse,
    MessageResponse,
    ProfilePublic,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    ResendConfirmationRequest,
    ResetPasswordRequest,
    SessionResponse,
    UserPublic,
)
from app.schemas.blog import MediaSignRequest, MediaSignResponse

logger = logging.getLogger(__name__)

router = APIRouter()

PROFILE_FIELDS = "full_name, avatar_url, role, date_of_birth, phone, address, city, country"

AVATAR_BUCKET = "avatars"
AVATAR_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif", "avif"}


# Causes connues d'un refus de Supabase, à dire clairement à l'utilisateur.
_AUTH_ERRORS = {
    "weak_password": (status.HTTP_422_UNPROCESSABLE_ENTITY, "Mot de passe trop simple ou déjà divulgué"),
    "same_password": (status.HTTP_422_UNPROCESSABLE_ENTITY, "Le nouveau mot de passe doit être différent"),
    "over_request_rate_limit": (status.HTTP_429_TOO_MANY_REQUESTS, "Trop de tentatives, patientez un peu"),
    "over_email_send_rate_limit": (status.HTTP_429_TOO_MANY_REQUESTS, "Trop d'emails demandés, patientez un peu"),
}


def _auth_failure(exc: AuthError, status_code: int, detail: str) -> HTTPException:
    """Réponse HTTP pour une erreur Supabase ; `status_code`/`detail` par défaut."""
    if isinstance(exc, AuthRetryableError):
        return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Service momentanément indisponible")
    return HTTPException(*_AUTH_ERRORS.get(exc.code or "", (status_code, detail)))


def _login_url() -> str:
    return f"{get_settings().frontend_url}/auth?mode=login"


def _sign_in(email: str, password: str):
    """Ouvre une session sur un client neuf ; retourne (client, résultat)."""
    client = new_anon_client()
    return client, client.auth.sign_in_with_password({"email": email, "password": password})


def _confirm_current_password(user: CurrentUser, password: str):
    try:
        return _sign_in(user.email, password)
    except AuthError as exc:
        raise _auth_failure(exc, status.HTTP_400_BAD_REQUEST, "Mot de passe actuel incorrect")


def _fetch_profile(user_id: str) -> dict:
    result = (
        get_service_client()
        .table("profiles")
        .select(PROFILE_FIELDS)
        .eq("id", user_id)
        .single()
        .execute()
    )
    return result.data or {}


def _session_response(session, user) -> SessionResponse:
    profile = _fetch_profile(user.id)
    return SessionResponse(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        expires_in=session.expires_in or 3600,
        user=UserPublic(
            id=user.id,
            email=user.email or "",
            name=profile.get("full_name") or (user.email or "").split("@")[0],
            role=profile.get("role", "user"),
            avatar_url=profile.get("avatar_url"),
        ),
    )


# ─────────────────────────────────────────────────────────────────────────────


@router.post("/register", response_model=RegisterResponse)
@limiter.limit("5/minute")
def register(request: Request, payload: RegisterRequest):
    try:
        result = new_anon_client().auth.sign_up(
            {
                "email": payload.email,
                "password": payload.password,
                "options": {
                    "data": {"full_name": payload.full_name},
                    "email_redirect_to": _login_url(),
                },
            }
        )
    except AuthError as exc:
        if "already registered" in str(exc.message).lower():
            raise HTTPException(status.HTTP_409_CONFLICT, "Un compte existe déjà avec cet email")
        logger.warning("Echec d'inscription: %s", exc.message)
        raise _auth_failure(
            exc, status.HTTP_400_BAD_REQUEST, "Inscription impossible, vérifiez vos informations"
        )

    # Si la confirmation d'email est activée côté Supabase, session est None :
    # l'utilisateur doit cliquer le lien reçu avant de pouvoir se connecter.
    if result.session is None:
        # Adresse déjà inscrite : Supabase répond comme pour un nouveau compte, sans
        # identité et sans email. On prévient le titulaire, pas l'auteur de la requête.
        if result.user is not None and not result.user.identities:
            email_service.send_account_exists(payload.email)
        return RegisterResponse(requires_email_confirmation=True)

    email_service.send_welcome(payload.email, payload.full_name)
    account_security.check_device(result.user, payload.device_id, request.headers.get("user-agent", ""))
    return RegisterResponse(
        requires_email_confirmation=False,
        session=_session_response(result.session, result.user),
    )


@router.post("/login", response_model=SessionResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest):
    try:
        _, result = _sign_in(payload.email, payload.password)
    except AuthError as exc:
        if "email not confirmed" in str(exc.message).lower():
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Email non confirmé — vérifiez votre boîte mail")
        raise _auth_failure(exc, status.HTTP_401_UNAUTHORIZED, "Email ou mot de passe incorrect")

    account_security.check_device(result.user, payload.device_id, request.headers.get("user-agent", ""))
    return _session_response(result.session, result.user)


@router.post("/refresh", response_model=SessionResponse)
@limiter.limit("30/minute")
def refresh(request: Request, payload: RefreshRequest):
    try:
        result = new_anon_client().auth.refresh_session(payload.refresh_token)
    except AuthRetryableError as exc:
        # Panne passagère : un 401 effacerait une session encore valable.
        raise _auth_failure(exc, status.HTTP_503_SERVICE_UNAVAILABLE, "")
    except Exception:
        # supabase-py lève des types variés selon le défaut du token
        # (AuthApiError, AuthSessionMissingError, token malformé...) :
        # dans tous les cas la session n'est pas renouvelable => 401.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expirée, reconnectez-vous")

    if result.session is None or result.user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expirée, reconnectez-vous")

    return _session_response(result.session, result.user)


@router.post("/logout", response_model=MessageResponse)
def logout(user: CurrentUser = Depends(get_current_user)):
    try:
        # « local » : ferme cette session, pas celles des autres appareils.
        get_service_client().auth.admin.sign_out(user.access_token, "local")
    except AuthError:
        pass  # le token est peut-être déjà révoqué — la déconnexion reste effective
    return MessageResponse(message="Déconnecté")


@router.post("/forgot-password", response_model=MessageResponse)
@limiter.limit("3/minute")
def forgot_password(request: Request, payload: ForgotPasswordRequest):
    settings = get_settings()
    try:
        new_anon_client().auth.reset_password_for_email(
            payload.email,
            {"redirect_to": f"{settings.frontend_url}/reset-password"},
        )
    except AuthError as exc:
        # Ne pas révéler si l'email existe ou non : même réponse, erreur dans les logs
        logger.error("forgot-password, email non envoyé : %s", exc.message)
    return MessageResponse(message="Si un compte existe, un email de réinitialisation a été envoyé")


@router.post("/resend-confirmation", response_model=MessageResponse)
@limiter.limit("3/minute")
def resend_confirmation(request: Request, payload: ResendConfirmationRequest):
    try:
        new_anon_client().auth.resend(
            {"type": "signup", "email": payload.email, "options": {"email_redirect_to": _login_url()}}
        )
    except AuthError as exc:
        # Même règle que pour le mot de passe oublié
        logger.error("resend-confirmation, email non envoyé : %s", exc.message)
    return MessageResponse(message="Si un compte attend une confirmation, un email a été envoyé")


@router.post("/reset-password", response_model=MessageResponse)
@limiter.limit("5/minute")
def reset_password(request: Request, payload: ResetPasswordRequest):
    claims = verify_email_link_jwt(payload.access_token)
    try:
        get_service_client().auth.admin.update_user_by_id(
            claims["sub"], {"password": payload.new_password}
        )
    except AuthError as exc:
        logger.warning("reset-password: %s", exc.message)
        raise _auth_failure(exc, status.HTTP_400_BAD_REQUEST, "Réinitialisation impossible, redemandez un lien")

    # Le compte a pu être ouvert par un tiers : on ferme toutes ses sessions.
    # Supabase le fait déjà quand le mot de passe change, d'où l'erreur ignorée.
    with suppress(AuthError):
        get_service_client().auth.admin.sign_out(payload.access_token, "global")

    email_service.send_password_changed(claims.get("email", ""))
    return MessageResponse(message="Mot de passe mis à jour")


@router.post("/change-password", response_model=SessionResponse)
@limiter.limit("5/minute")
def change_password(
    request: Request,
    payload: ChangePasswordRequest,
    user: CurrentUser = Depends(get_current_user),
):
    _confirm_current_password(user, payload.current_password)
    try:
        get_service_client().auth.admin.update_user_by_id(
            user.id, {"password": payload.new_password}
        )
    except AuthError as exc:
        logger.warning("change-password: %s", exc.message)
        raise _auth_failure(exc, status.HTTP_400_BAD_REQUEST, "Changement de mot de passe impossible")

    email_service.send_password_changed(user.email)

    # Supabase ferme alors toutes les sessions, y compris celle-ci : on en rouvre
    # une, et on ferme celles qui resteraient ailleurs.
    try:
        client, result = _sign_in(user.email, payload.new_password)
        client.auth.sign_out({"scope": "others"})
    except AuthError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Mot de passe mis à jour, reconnectez-vous")
    return _session_response(result.session, result.user)


@router.post("/change-email", response_model=ChangeEmailResponse)
@limiter.limit("3/minute")
def change_email(
    request: Request,
    payload: ChangeEmailRequest,
    user: CurrentUser = Depends(get_current_user),
):
    new_email = payload.new_email.lower()
    if new_email == user.email.lower():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "C'est déjà l'adresse de votre compte")

    client, _ = _confirm_current_password(user, payload.current_password)
    try:
        updated = client.auth.update_user({"email": new_email}, {"email_redirect_to": _login_url()}).user
        # Confirmation désactivée dans Supabase : l'adresse change aussitôt, et la
        # session doit être renouvelée pour porter la nouvelle.
        confirmed = (updated.email or "").lower() == new_email
        refreshed = client.auth.refresh_session() if confirmed else None
        if not confirmed:
            client.auth.sign_out({"scope": "local"})
    except AuthError as exc:
        logger.warning("change-email: %s", exc.message)
        raise _auth_failure(exc, status.HTTP_400_BAD_REQUEST, "Cette adresse ne peut pas être utilisée")

    email_service.send_email_change(user.email, new_email, confirmed=confirmed)
    return ChangeEmailResponse(
        requires_email_confirmation=not confirmed,
        session=_session_response(refreshed.session, refreshed.user) if refreshed else None,
    )


# ─────────────────────────────────────────────────────────────────────────────


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser = Depends(get_current_user)):
    profile = _fetch_profile(user.id)
    return MeResponse(
        user=UserPublic(
            id=user.id,
            email=user.email,
            name=user.full_name,
            role=user.role,
            avatar_url=user.avatar_url,
        ),
        profile=ProfilePublic(**{k: v for k, v in profile.items() if k != "role"}),
    )


@router.put("/me/profile", response_model=ProfilePublic)
def update_profile(
    payload: ProfileUpdateRequest,
    user: CurrentUser = Depends(get_current_user),
):
    values = payload.model_dump()
    if values["date_of_birth"] is not None:
        values["date_of_birth"] = values["date_of_birth"].isoformat()

    result = (
        get_service_client()
        .table("profiles")
        .update(values)
        .eq("id", user.id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profil introuvable")
    row = result.data[0]
    return ProfilePublic(**{k: row.get(k) for k in ProfilePublic.model_fields})


# ── Photo de profil ──────────────────────────────────────────────────────────


@router.post("/me/avatar/sign", response_model=MediaSignResponse)
def sign_avatar_upload(payload: MediaSignRequest, user: CurrentUser = Depends(get_current_user)):
    ext = payload.filename.rsplit(".", 1)[-1].lower() if "." in payload.filename else ""
    if not payload.content_type.startswith("image/") or ext not in AVATAR_EXTENSIONS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Format non supporté — images uniquement (png, jpg, webp, gif, avif)",
        )

    path = f"{user.id}/{secrets.token_hex(4)}-{int(datetime.now(timezone.utc).timestamp())}.{ext}"
    storage = get_service_client().storage.from_(AVATAR_BUCKET)
    signed = storage.create_signed_upload_url(path)
    return MediaSignResponse(
        upload_url=signed["signed_url"],
        path=path,
        public_url=storage.get_public_url(path),
    )


@router.put("/me/avatar", response_model=ProfilePublic)
def update_avatar(payload: AvatarUpdateRequest, user: CurrentUser = Depends(get_current_user)):
    result = (
        get_service_client()
        .table("profiles")
        .update({"avatar_url": payload.avatar_url})
        .eq("id", user.id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profil introuvable")
    row = result.data[0]
    return ProfilePublic(**{k: row.get(k) for k in ProfilePublic.model_fields})
