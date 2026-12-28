from datetime import datetime

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)


class WorkspaceRegisterRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    first_name: str = Field(
        validation_alias=AliasChoices("firstName", "first_name"),
        min_length=1,
        max_length=50,
    )
    last_name: str = Field(
        default="",
        validation_alias=AliasChoices("lastName", "last_name"),
        max_length=50,
    )
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    username: str | None = Field(default=None, max_length=50)

    @field_validator("first_name", "last_name")
    @classmethod
    def strip_name(cls, value: str, info) -> str:
        cleaned = value.strip()
        if not cleaned and info.field_name == "first_name":
            raise ValueError("First name is required.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 bytes.")
        return value


class WorkspaceLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class WorkspaceLinkCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    destination_url: str = Field(
        validation_alias=AliasChoices("destinationUrl", "destination_url"),
        min_length=1,
        max_length=2048,
    )
    alias: str | None = Field(
        default=None,
        validation_alias=AliasChoices("alias", "code"),
    )
    expires_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("expiresAt", "expires_at"),
    )
    max_clicks: int | None = Field(
        default=None,
        validation_alias=AliasChoices("maxClicks", "max_clicks"),
        ge=1,
        le=1000000,
    )


class WorkspaceLinkUpdateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    destination_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("destinationUrl", "destination_url"),
        max_length=2048,
    )
    expires_at: datetime | None = Field(
        default=None,
        validation_alias=AliasChoices("expiresAt", "expires_at"),
    )
    max_clicks: int | None = Field(
        default=None,
        validation_alias=AliasChoices("maxClicks", "max_clicks"),
        ge=1,
        le=1000000,
    )
    status: str | None = None
    is_active: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("isActive", "is_active"),
    )
    alias: str | None = Field(default=None, max_length=32)
