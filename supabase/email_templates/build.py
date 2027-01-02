"""Génère les modèles d'emails à coller dans Supabase, avec la mise en page du back.

    .venv/bin/python supabase/email_templates/build.py

Les `{{ .… }}` sont remplacés par Supabase au moment de l'envoi.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from app.services.email_layout import render_email  # noqa: E402

SITE_URL = "https://portfolio-sv-nine.vercel.app"
LINK = "{{ .ConfirmationURL }}"
IGNORE = "Vous n'êtes pas à l'origine de cette demande ? Ignorez cet email : rien ne changera."

TEMPLATES = {
    "confirm_signup": {
        "title": "Confirmez votre adresse email",
        "paragraphs": [
            "Bienvenue ! Il ne reste qu'une étape pour ouvrir votre espace de formation : "
            "confirmer que cette adresse est bien la vôtre."
        ],
        "button": ("Confirmer mon adresse", LINK),
        "note": IGNORE,
    },
    "reset_password": {
        "title": "Choisissez un nouveau mot de passe",
        "paragraphs": [
            "Vous avez demandé à changer le mot de passe de votre compte. "
            "Le lien ci-dessous est valable une heure et ne sert qu'une fois."
        ],
        "button": ("Changer mon mot de passe", LINK),
        "note": IGNORE,
    },
    "change_email": {
        "title": "Confirmez le changement d'adresse",
        "paragraphs": ["Une nouvelle adresse a été demandée pour votre compte. Confirmez-la pour qu'elle soit prise en compte."],
        "details": [("Adresse actuelle", "{{ .Email }}"), ("Nouvelle adresse", "{{ .NewEmail }}")],
        "button": ("Confirmer le changement", LINK),
        "note": "Vous n'êtes pas à l'origine de cette demande ? N'ouvrez pas le lien et changez votre mot de passe sans attendre.",
    },
}

if __name__ == "__main__":
    for name, content in TEMPLATES.items():
        html = render_email(
            **content, logo_url=f"{SITE_URL}/marque/motango-sv-email.png", site_url=SITE_URL, sender_name="Valmy Mabika", show_link=True
        )
        (HERE / f"{name}.html").write_text(html, encoding="utf-8")
        print(f"{name}.html")
