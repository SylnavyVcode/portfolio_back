"""Cycle de vie d'un compte, de l'inscription au changement d'adresse.

Le back et le vrai client supabase-py dialoguent avec tests/fake_supabase.py.
"""

import pytest

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.db.supabase_client import get_service_client
from app.services import email_service
from tests.fake_supabase import FakeSupabase

EMAIL, PASSWORD, NEW_PASSWORD = "ada@example.com", "phrase-de-passe-1", "phrase-de-passe-2"


@pytest.fixture()
def supabase(monkeypatch):
    settings = get_settings()
    fake = FakeSupabase(settings.supabase_jwt_secret)
    monkeypatch.setattr(settings, "supabase_url", fake.url)
    get_service_client.cache_clear()
    monkeypatch.setattr(limiter, "enabled", False)
    yield fake
    fake.close()
    get_service_client.cache_clear()


@pytest.fixture()
def sent(monkeypatch):
    """Emails envoyés par le back : liste de (destinataire, sujet, html)."""
    mails = []
    monkeypatch.setattr(
        email_service, "_send", lambda to, subject, *content, **blocks: mails.append((to, subject, f"{content}{blocks}"))
    )
    return mails


def post(client, path, session=None, **body):
    headers = {"Authorization": f"Bearer {session['access_token']}"} if session else {}
    return client.post(f"/api/auth/{path}", json=body, headers=headers)


def register(client, email=EMAIL, **extra):
    return post(client, "register", email=email, password=PASSWORD, full_name=extra.pop("full_name", "Ada"), **extra)


def login(client, password=PASSWORD, email=EMAIL, device_id="portable"):
    return post(client, "login", email=email, password=password, device_id=device_id)


def is_alive(client, session):
    return post(client, "refresh", refresh_token=session["refresh_token"]).status_code == 200


@pytest.fixture()
def member(client, supabase, sent):
    """Compte confirmé et connecté sur l'appareil « portable »."""
    register(client)
    supabase.click_link(supabase.mails[-1])
    session = login(client).json()
    sent.clear()
    supabase.mails.clear()
    return session


# ── Inscription et confirmation ──────────────────────────────────────────────


def test_registration_requires_the_email_link(client, supabase, sent):
    assert register(client).json() == {"requires_email_confirmation": True, "session": None}
    assert supabase.mails[-1]["to"] == EMAIL
    assert supabase.mails[-1]["redirect_to"].endswith("/auth?mode=login")
    # Un lien « pkce » serait inutilisable : le back ne garde pas le secret associé.
    assert not supabase.saw_pkce
    assert login(client).status_code == 403

    post(client, "resend-confirmation", email=EMAIL)
    assert [m["type"] for m in supabase.mails] == ["signup", "signup"]

    supabase.click_link(supabase.mails[-1])
    assert login(client).json()["user"]["email"] == EMAIL


def test_registration_does_not_reveal_an_existing_account(client, member, sent):
    assert register(client).json() == {"requires_email_confirmation": True, "session": None}
    assert [(to, subject) for to, subject, _ in sent] == [(EMAIL, "Vous avez déjà un compte")]


def test_registration_without_confirmation_opens_a_session(client, supabase, sent):
    supabase.confirm_email = False
    assert register(client).json()["session"]["user"]["name"] == "Ada"
    assert [to for to, *_ in sent] == [EMAIL]
    assert register(client).status_code == 409


def test_name_cannot_inject_html_in_emails(client, supabase, sent):
    supabase.confirm_email = False
    register(client, full_name='<a href="https://piege.test">Cliquez</a>')
    assert "<a href" not in sent[0][2]


# ── Connexion ────────────────────────────────────────────────────────────────


def test_wrong_password_and_unknown_account_look_the_same(client, member):
    wrong, unknown = login(client, "mauvais"), login(client, email="inconnu@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_only_an_unknown_device_triggers_an_alert(client, member, sent):
    login(client, device_id="portable")
    assert sent == []
    login(client, device_id="autre-appareil")
    assert [(to, subject) for to, subject, _ in sent] == [(EMAIL, "Nouvelle connexion à votre compte")]
    login(client, device_id="autre-appareil")
    assert len(sent) == 1
    login(client, device_id=None)
    assert len(sent) == 2


def test_outage_does_not_look_like_an_expired_session(client, supabase, member):
    supabase.down = True
    assert post(client, "refresh", refresh_token=member["refresh_token"]).status_code == 503
    assert login(client).status_code == 503


def test_logout_only_closes_this_device(client, member):
    phone = login(client, device_id="telephone").json()
    assert post(client, "logout", member).status_code == 200
    assert not is_alive(client, member)
    assert is_alive(client, phone)


# ── Mot de passe ─────────────────────────────────────────────────────────────


def test_forgotten_password(client, supabase, member, sent):
    known, unknown = (post(client, "forgot-password", email=e) for e in (EMAIL, "inconnu@example.com"))
    assert known.json() == unknown.json()
    assert len(supabase.mails) == 1
    assert supabase.mails[0]["redirect_to"].endswith("/reset-password")
    assert not supabase.saw_pkce

    link = supabase.click_link(supabase.mails[0])
    response = post(client, "reset-password", access_token=link["access_token"], new_password=NEW_PASSWORD)
    assert response.status_code == 200
    assert login(client).status_code == 401
    assert login(client, NEW_PASSWORD).status_code == 200
    assert not is_alive(client, member)
    assert (EMAIL, "Votre mot de passe a été modifié") in [(to, subject) for to, subject, _ in sent]


def test_a_session_token_cannot_reset_the_password(client, supabase, member):
    old_link = supabase.open_session(supabase.by_email(EMAIL), "otp", age=7200)
    for token in (member["access_token"], old_link["access_token"], "n-importe-quoi"):
        assert post(client, "reset-password", access_token=token, new_password=NEW_PASSWORD).status_code == 401
    assert login(client).status_code == 200


def test_change_password_keeps_this_device_and_closes_others(client, member, sent):
    phone = login(client, device_id="portable").json()
    wrong = post(client, "change-password", member, current_password="mauvais", new_password=NEW_PASSWORD)
    assert wrong.status_code == 400
    assert sent == []

    changed = post(client, "change-password", member, current_password=PASSWORD, new_password=NEW_PASSWORD)
    assert changed.status_code == 200
    assert is_alive(client, changed.json())
    assert not is_alive(client, phone)
    assert login(client).status_code == 401
    assert [subject for _, subject, _ in sent] == ["Votre mot de passe a été modifié"]


# ── Adresse email ────────────────────────────────────────────────────────────


def test_change_email_waits_for_the_link(client, supabase, member, sent):
    new = "ada.nouvelle@example.com"
    assert post(client, "change-email", member, current_password="mauvais", new_email=new).status_code == 400
    assert post(client, "change-email", member, current_password=PASSWORD, new_email=EMAIL).status_code == 400

    response = post(client, "change-email", member, current_password=PASSWORD, new_email=new)
    assert response.json() == {"requires_email_confirmation": True, "session": None}
    assert [(m["type"], m["to"]) for m in supabase.mails] == [("email_change", new)]
    assert [to for to, *_ in sent] == [EMAIL]  # l'ancienne adresse est prévenue
    assert login(client).status_code == 200  # rien ne change avant le clic

    supabase.click_link(supabase.mails[-1])
    assert login(client).status_code == 401
    assert login(client, email=new).status_code == 200
    refreshed = post(client, "refresh", refresh_token=member["refresh_token"]).json()
    assert refreshed["user"]["email"] == new


def test_change_email_without_confirmation_renews_the_session(client, supabase, member, sent):
    supabase.confirm_email = False
    new = "ada.nouvelle@example.com"
    body = post(client, "change-email", member, current_password=PASSWORD, new_email=new).json()
    assert body["requires_email_confirmation"] is False
    assert body["session"]["user"]["email"] == new
    assert [to for to, *_ in sent] == [EMAIL]


def test_change_email_refuses_a_taken_address(client, supabase, member):
    register(client, email="prise@example.com")
    response = post(client, "change-email", member, current_password=PASSWORD, new_email="prise@example.com")
    assert response.status_code == 400
    assert post(client, "change-email", current_password=PASSWORD, new_email="x@example.com").status_code == 401


# ── Limite de tentatives ─────────────────────────────────────────────────────


def test_login_is_rate_limited_per_visitor(client, supabase, monkeypatch):
    monkeypatch.setattr(limiter, "enabled", True)
    monkeypatch.setenv("VERCEL", "1")
    limiter.reset()
    body = {"email": EMAIL, "password": "mauvais"}

    def attempt(ip):
        return client.post("/api/auth/login", json=body, headers={"x-real-ip": ip}).status_code

    assert [attempt("203.0.113.1") for _ in range(11)] == [401] * 10 + [429]
    assert attempt("203.0.113.2") == 401
    limiter.reset()
