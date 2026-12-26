"""Tests du service email Brevo : no-op sans clé, payload correct avec clé,
et aucun échec propagé au flux appelant."""

import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import email_service


def settings_stub(**overrides):
    values = {
        "brevo_api_key": "",
        "email_sender_name": "Valmy Mabika",
        "email_sender_address": "",
        "email_logo_url": "https://site.test/logo.png",
        "frontend_url": "https://site.test",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_noop_without_api_key(monkeypatch):
    monkeypatch.setattr(email_service, "get_settings", lambda: settings_stub())

    def forbidden(*_a, **_k):
        raise AssertionError("httpx.post ne doit pas être appelé sans clé API")

    monkeypatch.setattr(email_service.httpx, "post", forbidden)
    email_service.send_welcome("user@example.com", "Test")  # ne doit pas lever


def test_sends_correct_payload(monkeypatch):
    monkeypatch.setattr(
        email_service,
        "get_settings",
        lambda: settings_stub(brevo_api_key="key-123", email_sender_address="no-reply@valmy.dev"),
    )
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append({"url": url, "headers": headers, "json": json})
        return SimpleNamespace(raise_for_status=lambda: None)

    monkeypatch.setattr(email_service.httpx, "post", fake_post)

    email_service.send_payment_confirmed("client@example.com", "ord-1", 69.0)

    assert len(calls) == 1
    call = calls[0]
    assert call["url"] == email_service.BREVO_API_URL
    assert call["headers"]["api-key"] == "key-123"
    assert call["json"]["sender"] == {"name": "Valmy Mabika", "email": "no-reply@valmy.dev"}
    assert call["json"]["to"] == [{"email": "client@example.com"}]
    assert "69.00" in call["json"]["htmlContent"]
    assert "ord-1" in call["json"]["htmlContent"]


def test_send_failure_does_not_raise(monkeypatch):
    monkeypatch.setattr(
        email_service,
        "get_settings",
        lambda: settings_stub(brevo_api_key="key-123", email_sender_address="no-reply@valmy.dev"),
    )

    def failing_post(*_a, **_k):
        raise ConnectionError("réseau indisponible")

    monkeypatch.setattr(email_service.httpx, "post", failing_post)
    email_service.send_cash_validated("client@example.com", "ord-2", 30.0)  # ne doit pas lever


def test_empty_recipient_skipped(monkeypatch):
    monkeypatch.setattr(
        email_service,
        "get_settings",
        lambda: settings_stub(brevo_api_key="key-123", email_sender_address="no-reply@valmy.dev"),
    )

    def forbidden(*_a, **_k):
        raise AssertionError("httpx.post ne doit pas être appelé sans destinataire")

    monkeypatch.setattr(email_service.httpx, "post", forbidden)
    email_service.send_welcome("", "Test")


def test_every_email_has_logo_and_valid_links(monkeypatch):
    monkeypatch.setattr(
        email_service,
        "get_settings",
        lambda: settings_stub(brevo_api_key="key-123", email_sender_address="no-reply@valmy.dev"),
    )
    pages = []
    monkeypatch.setattr(
        email_service.httpx,
        "post",
        lambda *_a, json, **_k: pages.append(json["htmlContent"]) or SimpleNamespace(raise_for_status=lambda: None),
    )

    to = "client@example.com"
    email_service.send_welcome(to, "Ada")
    email_service.send_account_exists(to)
    email_service.send_new_login(to, "Firefox <script>")
    email_service.send_password_changed(to)
    email_service.send_email_change(to, "nouvelle@example.com", confirmed=False)
    email_service.send_cash_order_pending(to, "ord-1", 10)
    email_service.send_payment_confirmed(to, "ord-1", 10)
    email_service.send_cash_validated(to, "ord-1", 10)

    assert len(pages) == 8
    for html in pages:
        assert 'src="https://site.test/logo.png"' in html
        assert "<script" not in html
        assert all(link.startswith("https://site.test") for link in re.findall(r'href="([^"]*)"', html))


def test_supabase_templates_are_up_to_date():
    """Les fichiers à coller dans Supabase suivent la mise en page du back."""
    folder = Path(__file__).parents[1] / "supabase/email_templates"
    before = {f.name: f.read_text(encoding="utf-8") for f in folder.glob("*.html")}
    subprocess.run([sys.executable, str(folder / "build.py")], check=True, capture_output=True)
    assert before == {f.name: f.read_text(encoding="utf-8") for f in folder.glob("*.html")}
    assert len(before) == 3
    assert all("{{ .ConfirmationURL }}" in html for html in before.values())
