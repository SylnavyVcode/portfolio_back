"""Mini-serveur Supabase (Auth + table profiles) pour tester le cycle de compte.

Le vrai client supabase-py lui parle en HTTP : on teste donc les requêtes et les
erreurs réelles de la bibliothèque, sans projet Supabase ni envoi d'email.
Règles reprises de Supabase Auth : rotation des refresh tokens, fermeture des
sessions quand le mot de passe change, réponse neutre pour une adresse déjà inscrite.
"""

import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import jwt


class Reject(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


class FakeSupabase:
    def __init__(self, jwt_secret: str):
        self.secret = jwt_secret
        self.confirm_email = True
        self.down = False
        self.saw_pkce = False  # une demande de lien « pkce » a été reçue
        self.users: dict[str, dict] = {}
        self.sessions: dict[str, dict] = {}  # refresh token -> session
        self.mails: list[dict] = []  # emails envoyés par Supabase lui-même
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self):
                url = urlsplit(self.path)
                length = int(self.headers.get("content-length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                token = (self.headers.get("authorization") or "").removeprefix("Bearer ")
                try:
                    if fake.down:
                        raise Reject(503, "", "indisponible")
                    status, data = 200, fake.handle(self.command, url.path, query, body, token)
                except Reject as exc:
                    status, data = exc.status, {"error_code": exc.code, "msg": exc.message}
                payload = b"" if data is None else json.dumps(data).encode()
                self.send_response(204 if data is None else status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            do_GET = do_POST = do_PUT = do_PATCH = _handle

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    # ── données ──────────────────────────────────────────────────────────────
    def by_email(self, email: str) -> dict | None:
        return next((u for u in self.users.values() if u["email"] == email.lower()), None)

    def _public(self, user: dict, **overrides) -> dict:
        now = "2026-12-26T10:00:00Z"
        return {
            "id": user["id"], "aud": "authenticated", "role": "authenticated",
            "email": user["email"], "email_confirmed_at": now if user["confirmed"] else None,
            "app_metadata": user["app_metadata"], "user_metadata": user["user_metadata"],
            "identities": [{
                "id": user["id"], "identity_id": user["id"], "user_id": user["id"], "identity_data": {},
                "provider": "email", "created_at": now, "last_sign_in_at": now, "updated_at": now,
            }],
            "created_at": now, "updated_at": now, **overrides,
        }

    def open_session(self, user: dict, method: str = "password", age: int = 0) -> dict:
        session_id, refresh = str(uuid.uuid4()), uuid.uuid4().hex
        self.sessions[refresh] = {"id": session_id, "user": user["id"], "method": method}
        access = jwt.encode({
            "sub": user["id"], "email": user["email"], "aud": "authenticated", "session_id": session_id,
            "exp": int(time.time()) + 3600, "amr": [{"method": method, "timestamp": int(time.time()) - age}],
        }, self.secret, algorithm="HS256")
        return {
            "access_token": access, "refresh_token": refresh, "token_type": "bearer",
            "expires_in": 3600, "expires_at": int(time.time()) + 3600, "user": self._public(user),
        }

    def click_link(self, mail: dict) -> dict:
        """Clic sur le lien du dernier email : retourne la session qu'il ouvre."""
        user = self.users[mail["user"]]
        user["confirmed"] = True
        if mail["type"] == "email_change":
            user["email"] = mail["to"]
        return self.open_session(user, "otp")

    def _close(self, user_id: str, keep: str | None = None, only: str | None = None):
        self.sessions = {
            r: s for r, s in self.sessions.items()
            if s["user"] != user_id or s["id"] == keep or (only and s["id"] != only)
        }

    def _mail(self, kind: str, user: dict, to: str, redirect: str | None):
        self.mails.append({"type": kind, "user": user["id"], "to": to, "redirect_to": redirect})

    def _set_password(self, user: dict, password: str):
        user["password"] = password
        self._close(user["id"])

    # ── routes ───────────────────────────────────────────────────────────────
    def handle(self, method: str, path: str, query: dict, body: dict, token: str):
        if path == "/rest/v1/profiles":
            user = self.users[query["id"].removeprefix("eq.")]
            return {"full_name": user["user_metadata"].get("full_name", ""), "role": "user", "avatar_url": None}

        route = path.removeprefix("/auth/v1/")
        redirect = query.get("redirect_to")
        self.saw_pkce |= bool(body.get("code_challenge"))

        if route == "signup":
            existing = self.by_email(body["email"])
            if existing:
                if self.confirm_email:
                    return self._public(existing, id=str(uuid.uuid4()), identities=[])
                raise Reject(422, "user_already_exists", "User already registered")
            user = {
                "id": str(uuid.uuid4()), "email": body["email"].lower(), "password": body["password"],
                "confirmed": not self.confirm_email, "app_metadata": {}, "user_metadata": body.get("data") or {},
            }
            self.users[user["id"]] = user
            if self.confirm_email:
                self._mail("signup", user, user["email"], redirect)
                return self._public(user)
            return self.open_session(user)

        if route == "token" and query["grant_type"] == "password":
            user = self.by_email(body["email"])
            if not user or user["password"] != body["password"]:
                raise Reject(400, "invalid_credentials", "Invalid login credentials")
            if not user["confirmed"]:
                raise Reject(400, "email_not_confirmed", "Email not confirmed")
            return self.open_session(user)

        if route == "token":
            session = self.sessions.pop(body["refresh_token"], None)
            if not session:
                raise Reject(400, "refresh_token_not_found", "Invalid Refresh Token")
            return self.open_session(self.users[session["user"]], session["method"])

        if route in ("recover", "resend"):
            user = self.by_email(body["email"])
            if user and (route == "recover" or not user["confirmed"]):
                self._mail("recovery" if route == "recover" else "signup", user, user["email"], redirect)
            return {}

        if route.startswith("admin/users/"):
            user = self.users[route.rsplit("/", 1)[1]]
            if "password" in body:
                self._set_password(user, body["password"])
            user["app_metadata"].update(body.get("app_metadata") or {})
            return self._public(user)

        claims = jwt.decode(token, self.secret, algorithms=["HS256"], audience="authenticated")
        user = self.users[claims["sub"]]
        if not any(s["id"] == claims["session_id"] for s in self.sessions.values()):
            raise Reject(403, "session_not_found", "Session from session_id claim in JWT does not exist")

        if route == "logout":
            scope = query.get("scope", "global")
            self._close(
                user["id"],
                keep=claims["session_id"] if scope == "others" else None,
                only=claims["session_id"] if scope == "local" else None,
            )
            return None

        if route == "user" and method == "PUT":
            if self.by_email(body["email"]):
                raise Reject(422, "email_exists", "A user with this email address has already been registered")
            if self.confirm_email:
                self._mail("email_change", user, body["email"], redirect)
            else:
                user["email"] = body["email"]
            return self._public(user)

        raise Reject(404, "not_found", f"{method} {path}")
