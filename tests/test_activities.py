"""« Mes activités » : règles d'affichage, validation et accès administrateur."""

import uuid
from types import SimpleNamespace

import pytest

from tests.test_blog import override_user


class MemoryTable:
    """Table en mémoire : applique vraiment filtres, tris et écritures."""

    DEFAULTS = {
        "status": "draft", "title_en": "", "text_fr": "", "text_en": "", "place": "",
        "image_url": None, "link_url": None, "updated_at": "2027-01-02T10:00:00+00:00",
    }

    def __init__(self):
        self.rows: list[dict] = []

    def table(self, name):
        assert name == "activities"
        return Query(self)


class Query:
    def __init__(self, table):
        self.db, self.filters, self.orders, self.max, self.action = table, [], [], None, None

    def select(self, _columns):
        return self

    def insert(self, values):
        self.action = ("insert", values)
        return self

    def update(self, values):
        self.action = ("update", values)
        return self

    def delete(self):
        self.action = ("delete", None)
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def order(self, column, desc=False):
        self.orders.append((column, desc))
        return self

    def limit(self, count):
        self.max = count
        return self

    def execute(self):
        kind, values = self.action or ("select", None)
        if kind == "insert":
            row = {**MemoryTable.DEFAULTS, **values, "id": str(uuid.uuid4()), "created_at": len(self.db.rows)}
            self.db.rows.append(row)
            return SimpleNamespace(data=[row])
        rows = [r for r in self.db.rows if all(r[c] == v for c, v in self.filters)]
        if kind == "update":
            for row in rows:
                row.update(values)
        if kind == "delete":
            self.db.rows = [r for r in self.db.rows if r not in rows]
        for column, desc in reversed(self.orders):
            rows.sort(key=lambda r: r[column], reverse=desc)
        return SimpleNamespace(data=rows[: self.max])


@pytest.fixture()
def table(monkeypatch):
    fake = MemoryTable()
    monkeypatch.setattr("app.routers.activities.get_service_client", lambda: fake)
    return fake


@pytest.fixture()
def admin(client, table):
    app = override_user(client, role="admin")
    yield client
    app.dependency_overrides.clear()


def activity(**changes) -> dict:
    return {
        "kind": "teach",
        "title": {"fr": "Atelier Python"},
        "date": "2026-11-20",
        "status": "published",
        **changes,
    }


def create(client, **changes) -> dict:
    response = client.post("/api/admin/activities", json=activity(**changes))
    assert response.status_code == 201, response.text
    return response.json()


# ── Public ───────────────────────────────────────────────────────────────────


def test_public_list_hides_drafts_and_sorts_by_date(admin):
    create(admin, title={"fr": "Ancienne"}, date="2026-03-01")
    create(admin, title={"fr": "Récente"}, date="2026-12-15")
    create(admin, title={"fr": "Brouillon"}, date="2026-12-31", status="draft")

    items = admin.get("/api/activities").json()
    assert [item["title"]["fr"] for item in items] == ["Récente", "Ancienne"]
    assert "status" not in items[0]


def test_same_day_shows_last_created_first(admin):
    create(admin, title={"fr": "Matin"})
    create(admin, title={"fr": "Soir"})
    assert [i["title"]["fr"] for i in admin.get("/api/activities").json()] == ["Soir", "Matin"]


def test_public_list_limit(admin):
    create(admin)
    create(admin)
    assert len(admin.get("/api/activities?limit=1").json()) == 1
    assert admin.get("/api/activities?limit=101").status_code == 422


# ── Administration ───────────────────────────────────────────────────────────


def test_new_activity_is_a_draft_by_default(admin):
    payload = activity()
    del payload["status"]
    response = admin.post("/api/admin/activities", json=payload)
    assert response.json()["status"] == "draft"
    assert admin.get("/api/activities").json() == []


def test_partial_update_keeps_other_fields(admin):
    created = create(admin, place="Brazzaville", image_url="/images/a.webp", link_url="https://exemple.com")
    updated = admin.put(f"/api/admin/activities/{created['id']}", json={"status": "draft"}).json()
    assert updated == {**created, "status": "draft"}


def test_image_and_link_can_be_removed_but_not_the_date(admin):
    created = create(admin, image_url="/images/a.webp", link_url="https://exemple.com")
    updated = admin.put(
        f"/api/admin/activities/{created['id']}", json={"image_url": None, "link_url": None, "date": None}
    ).json()
    assert (updated["image"], updated["link"], updated["date"]) == (None, None, "2026-11-20")


def test_update_without_field_is_refused(admin):
    created = create(admin)
    assert admin.put(f"/api/admin/activities/{created['id']}", json={}).status_code == 400


def test_delete(admin):
    created = create(admin)
    assert admin.delete(f"/api/admin/activities/{created['id']}").status_code == 200
    assert admin.delete(f"/api/admin/activities/{created['id']}").status_code == 404


def test_unknown_or_invalid_id(admin):
    assert admin.put(f"/api/admin/activities/{uuid.uuid4()}", json={"place": "Dolisie"}).status_code == 404
    assert admin.put("/api/admin/activities/pas-un-uuid", json={"place": "Dolisie"}).status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "autre"},
        {"title": {"fr": "   "}},
        {"title": {"fr": "", "en": "Only English"}},
        {"date": "20/11/2026"},
        {"status": "archive"},
        {"link_url": "javascript:alert(1)"},
        {"link_url": "//exemple.com"},
        {"image_url": "data:text/html,x"},
        {"text": {"fr": "a" * 1001}},
    ],
)
def test_invalid_values_are_refused(admin, changes):
    assert admin.post("/api/admin/activities", json=activity(**changes)).status_code == 422


@pytest.mark.parametrize("link", ["https://exemple.com/a?b=1", "/blog/mon-article", "/"])
def test_valid_links(admin, link):
    assert create(admin, link_url=link)["link"] == link


@pytest.mark.parametrize("method, path", [("GET", ""), ("POST", ""), ("PUT", "/{id}"), ("DELETE", "/{id}")])
def test_admin_only(client, table, method, path):
    url = "/api/admin/activities" + path.format(id=uuid.uuid4())
    assert client.request(method, url, json=activity()).status_code == 401
    app = override_user(client, role="user")
    try:
        assert client.request(method, url, json=activity()).status_code == 403
    finally:
        app.dependency_overrides.clear()
