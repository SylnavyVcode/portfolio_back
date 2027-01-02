import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.blog import LocalizedText

ActivityKind = Literal["teach", "build", "learn", "share"]
PublishStatus = Literal["draft", "published"]

# Adresse web ou page du site. Écarte « javascript: » et les adresses « //… ».
WebLink = Annotated[str, StringConstraints(max_length=500, pattern=r"^(https?://\S+|/([^/\s]\S*)?)$")]
Place = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


class ActivityTitle(BaseModel):
    """Le français est obligatoire ; sans anglais, le site affiche le français."""

    fr: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    en: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] = ""


class ActivityText(BaseModel):
    fr: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    en: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class ActivityOut(BaseModel):
    id: str
    kind: ActivityKind
    title: LocalizedText
    text: LocalizedText
    place: str
    date: dt.date
    image: str | None = None
    link: str | None = None


class ActivityAdmin(ActivityOut):
    status: PublishStatus
    updated_at: dt.datetime | None = None


class ActivityCreate(BaseModel):
    kind: ActivityKind
    title: ActivityTitle
    text: ActivityText = Field(default_factory=ActivityText)
    place: Place = ""
    date: dt.date
    image_url: WebLink | None = None
    link_url: WebLink | None = None
    status: PublishStatus = "draft"


class ActivityUpdate(BaseModel):
    # Tous optionnels : mise à jour partielle
    kind: ActivityKind | None = None
    title: ActivityTitle | None = None
    text: ActivityText | None = None
    place: Place | None = None
    date: dt.date | None = None
    image_url: WebLink | None = None
    link_url: WebLink | None = None
    status: PublishStatus | None = None
