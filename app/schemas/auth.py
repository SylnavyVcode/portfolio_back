from datetime import date

from pydantic import BaseModel, EmailStr, Field


# ── Entrées ──────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    device_id: str | None = Field(default=None, max_length=64)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    # Identifiant aléatoire du navigateur : sert à signaler un nouvel appareil
    device_id: str | None = Field(default=None, max_length=64)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResendConfirmationRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    # Token "recovery" extrait par le front de l'URL de l'email Supabase
    access_token: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ChangeEmailRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_email: EmailStr


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    date_of_birth: date | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)


class AvatarUpdateRequest(BaseModel):
    avatar_url: str = Field(min_length=1, max_length=500)


# ── Sorties ──────────────────────────────────────────────────────────────────

class UserPublic(BaseModel):
    id: str
    email: str
    name: str
    role: str = "user"
    avatar_url: str | None = None


class ProfilePublic(BaseModel):
    full_name: str = ""
    avatar_url: str | None = None
    date_of_birth: date | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    country: str | None = None


class SessionResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    user: UserPublic


class RegisterResponse(BaseModel):
    requires_email_confirmation: bool
    session: SessionResponse | None = None


class ChangeEmailResponse(BaseModel):
    # True : la nouvelle adresse doit d'abord être confirmée par un lien
    requires_email_confirmation: bool
    session: SessionResponse | None = None


class MeResponse(BaseModel):
    user: UserPublic
    profile: ProfilePublic


class MessageResponse(BaseModel):
    message: str
