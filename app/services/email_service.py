"""Emails transactionnels via Brevo (API v3).

Comportement :
- BREVO_API_KEY vide => no-op journalisé (le site fonctionne sans email) ;
- un échec d'envoi est loggé mais ne casse JAMAIS le flux appelant
  (inscription, paiement...) — l'email est un effet de bord, pas une étape.

Les emails qui contiennent un lien secret (confirmation d'adresse, mot de passe
oublié, changement d'adresse) sont envoyés par Supabase Auth, pas d'ici.
Tout texte saisi par un utilisateur passe par `escape` avant d'entrer dans le HTML.
"""

import logging
from datetime import datetime, timezone
from html import escape

import httpx

from app.core.config import get_settings
from app.services.email_layout import LATERITE, render_email

logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"
TIMEOUT_SECONDS = 10


def _send(to_email: str, subject: str, title: str, paragraphs: list[str], **blocks) -> None:
    """`blocks` : `button`, `details`, `note` (voir `render_email`)."""
    settings = get_settings()
    if not settings.brevo_api_key or not settings.email_sender_address:
        logger.info("[email désactivé] à=%s sujet=%r", to_email, subject)
        return
    if not to_email:
        logger.warning("[email] destinataire vide, envoi ignoré (sujet=%r)", subject)
        return
    try:
        response = httpx.post(
            BREVO_API_URL,
            headers={"api-key": settings.brevo_api_key, "accept": "application/json"},
            json={
                "sender": {
                    "name": settings.email_sender_name,
                    "email": settings.email_sender_address,
                },
                "to": [{"email": to_email}],
                "subject": subject,
                "htmlContent": render_email(
                    title,
                    paragraphs,
                    logo_url=settings.email_logo_url,
                    site_url=settings.frontend_url,
                    sender_name=escape(settings.email_sender_name),
                    **blocks,
                ),
            },
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        logger.info("[email envoyé] à=%s sujet=%r", to_email, subject)
    except Exception:
        # L'email ne doit jamais faire échouer le flux appelant.
        logger.exception("Envoi d'email impossible (à=%s, sujet=%r)", to_email, subject)


# ── Emails transactionnels ───────────────────────────────────────────────────


def _url(path: str) -> str:
    return f"{get_settings().frontend_url}{path}"


def _link(path: str, label: str) -> str:
    return f'<a href="{_url(path)}" style="color:{LATERITE};">{label}</a>'


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%d/%m/%Y à %H:%M (UTC)")


def _euros(amount: float) -> str:
    return f"{amount:.2f} €"


def _not_you() -> str:
    return (
        "<strong>Ce n'était pas vous ?</strong> "
        + _link("/forgot-password", "Changez votre mot de passe tout de suite")
        + " : tous les appareils connectés seront déconnectés."
    )


def send_welcome(to_email: str, full_name: str) -> None:
    first_name = escape((full_name or "").strip())
    _send(
        to_email,
        "Bienvenue sur le site de Valmy Mabika",
        f"Bienvenue, {first_name} !" if first_name else "Bienvenue !",
        [
            "Votre compte est créé.",
            "Vous pouvez parcourir les formations, remplir votre panier et suivre vos commandes "
            "depuis votre espace personnel.",
        ],
        button=("Découvrir les formations", _url("/courses")),
    )


def send_account_exists(to_email: str) -> None:
    _send(
        to_email,
        "Vous avez déjà un compte",
        "Vous avez déjà un compte",
        [
            "Une inscription vient d'être demandée avec votre adresse, mais elle a déjà un compte. "
            "Il vous suffit de vous connecter.",
            f"Mot de passe perdu ? {_link('/forgot-password', 'Choisissez-en un nouveau')}.",
        ],
        button=("Me connecter", _url("/auth?mode=login")),
        note="Vous n'êtes pas à l'origine de cette demande ? Ignorez cet email : rien ne changera.",
    )


def send_new_login(to_email: str, user_agent: str) -> None:
    _send(
        to_email,
        "Nouvelle connexion à votre compte",
        "Connexion depuis un nouvel appareil",
        ["Votre compte vient d'être ouvert depuis un appareil que nous ne connaissons pas."],
        details=[("Date", _now()), ("Navigateur", escape(user_agent[:200]) or "Inconnu")],
        note=_not_you(),
    )


def send_password_changed(to_email: str) -> None:
    _send(
        to_email,
        "Votre mot de passe a été modifié",
        "Mot de passe modifié",
        ["Le mot de passe de votre compte vient d'être modifié. Vos autres appareils ont été déconnectés."],
        details=[("Date", _now())],
        note=_not_you(),
    )


def send_email_change(to_email: str, new_email: str, *, confirmed: bool) -> None:
    """Prévient l'ANCIENNE adresse, pour qu'un vol de compte ne passe pas inaperçu."""
    _send(
        to_email,
        "Changement de l'adresse email de votre compte",
        "Changement d'adresse email",
        [
            "L'adresse de votre compte vient d'être remplacée."
            if confirmed
            else "Une nouvelle adresse a été demandée pour votre compte. Elle sera active après confirmation."
        ],
        details=[("Nouvelle adresse", escape(new_email)), ("Date", _now())],
        note="<strong>Ce n'était pas vous ?</strong> " + _link("/contact", "Contactez-nous au plus vite") + ".",
    )


def send_cash_order_pending(to_email: str, order_id: str, total: float) -> None:
    _send(
        to_email,
        "Commande enregistrée, en attente de votre paiement",
        "Commande en attente de paiement",
        [
            "Votre commande est enregistrée. Vos formations seront débloquées dès réception de votre "
            "paiement en espèces, et vous recevrez un email de confirmation."
        ],
        details=[("Commande", order_id), ("Montant", _euros(total)), ("Paiement", "Espèces")],
        button=("Voir ma commande", _url("/admin?tab=orders")),
    )


def _send_courses_unlocked(to_email: str, subject: str, title: str, text: str, order_id: str, total: float) -> None:
    _send(
        to_email,
        subject,
        title,
        [text, "Vos formations sont disponibles dès maintenant. Bon apprentissage !"],
        details=[("Commande", order_id), ("Montant payé", _euros(total))],
        button=("Ouvrir mes formations", _url("/admin?tab=my-courses")),
    )


def send_payment_confirmed(to_email: str, order_id: str, total: float) -> None:
    _send_courses_unlocked(
        to_email,
        "Paiement confirmé, vos formations sont débloquées",
        "Merci pour votre achat !",
        "Votre paiement est confirmé.",
        order_id,
        total,
    )


def send_cash_validated(to_email: str, order_id: str, total: float) -> None:
    _send_courses_unlocked(
        to_email,
        "Paiement en espèces validé, vos formations sont débloquées",
        "Votre paiement est validé",
        "Nous avons bien reçu votre paiement en espèces.",
        order_id,
        total,
    )
