"""« Mes activités » du portfolio : lecture publique et administration."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db.supabase_client import get_service_client
from app.dependencies import require_admin
from app.schemas.activities import ActivityAdmin, ActivityCreate, ActivityOut, ActivityUpdate
from app.schemas.auth import MessageResponse
from app.schemas.blog import LocalizedText

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_admin)])

TABLE = "activities"
PUBLIC_COLUMNS = "id, kind, title_fr, title_en, text_fr, text_en, place, happened_on, image_url, link_url"
ADMIN_COLUMNS = PUBLIC_COLUMNS + ", status, updated_at"

# Seules colonnes que l'on peut vider ; ailleurs, `null` veut dire « ne change rien ».
NULLABLE_COLUMNS = {"image_url", "link_url"}


def _row_to_public(row: dict) -> dict:
    return {
        "id": row["id"],
        "kind": row["kind"],
        "title": LocalizedText(fr=row["title_fr"], en=row["title_en"]),
        "text": LocalizedText(fr=row["text_fr"], en=row["text_en"]),
        "place": row["place"],
        "date": row["happened_on"],
        "image": row["image_url"],
        "link": row["link_url"],
    }


def _row_to_admin(row: dict) -> ActivityAdmin:
    return ActivityAdmin(**_row_to_public(row), status=row["status"], updated_at=row["updated_at"])


def _payload_to_columns(payload: ActivityCreate | ActivityUpdate) -> dict:
    """Passe des champs {fr, en} aux colonnes de la table."""
    values: dict = {}
    for field, value in payload.model_dump(include=payload.model_fields_set, mode="json").items():
        if value is None and field not in NULLABLE_COLUMNS:
            continue
        if field in ("title", "text"):
            values[f"{field}_fr"] = value["fr"]
            values[f"{field}_en"] = value["en"]
        else:
            values["happened_on" if field == "date" else field] = value
    return values


def _latest_first(query):
    return query.order("happened_on", desc=True).order("created_at", desc=True)


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Activité introuvable")


@router.get("", response_model=list[ActivityOut])
def list_activities(limit: int = Query(default=50, ge=1, le=100)):
    query = get_service_client().table(TABLE).select(PUBLIC_COLUMNS).eq("status", "published")
    return [_row_to_public(row) for row in _latest_first(query).limit(limit).execute().data]


@admin_router.get("", response_model=list[ActivityAdmin])
def admin_list_activities():
    query = get_service_client().table(TABLE).select(ADMIN_COLUMNS)
    return [_row_to_admin(row) for row in _latest_first(query).execute().data]


@admin_router.post("", response_model=ActivityAdmin, status_code=status.HTTP_201_CREATED)
def admin_create_activity(payload: ActivityCreate):
    result = get_service_client().table(TABLE).insert(_payload_to_columns(payload)).execute()
    return _row_to_admin(result.data[0])


@admin_router.put("/{activity_id}", response_model=ActivityAdmin)
def admin_update_activity(activity_id: UUID, payload: ActivityUpdate):
    values = _payload_to_columns(payload)
    if not values:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Aucun champ à mettre à jour")
    result = get_service_client().table(TABLE).update(values).eq("id", str(activity_id)).execute()
    if not result.data:
        raise _not_found()
    return _row_to_admin(result.data[0])


@admin_router.delete("/{activity_id}", response_model=MessageResponse)
def admin_delete_activity(activity_id: UUID):
    result = get_service_client().table(TABLE).delete().eq("id", str(activity_id)).execute()
    if not result.data:
        raise _not_found()
    return MessageResponse(message="Activité supprimée")
