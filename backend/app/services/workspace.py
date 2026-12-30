import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.link_errors import LinkForbiddenError, LinkNotFoundError
from app.core.link_policy import LinkState, as_utc, evaluate_link_state
from app.core.security import create_access_token
from app.core.url_validation import validate_custom_code
from app.core.workspace_errors import WorkspaceApiError
from app.models.short_link import ShortLink
from app.models.user import User
from app.repositories import link as link_repository
from app.repositories import user as user_repository
from app.repositories import workspace as workspace_repository
from app.schemas.link import ShortLinkCreate, ShortLinkUpdate
from app.schemas.user import UserCreate, UserLogin
from app.schemas.workspace import (
    WorkspaceLinkCreateRequest,
    WorkspaceLinkUpdateRequest,
    WorkspaceLoginRequest,
    WorkspaceRegisterRequest,
)
from app.services import analytics as analytics_service
from app.services import auth as auth_service
from app.services import link as link_service

STATUS_MAP = {
    LinkState.ACTIVE: "ACTIVE",
    LinkState.INACTIVE: "DISABLED",
    LinkState.EXPIRED: "EXPIRED_BY_DATE",
    LinkState.QUOTA_EXCEEDED: "QUOTA_REACHED",
}

LINK_FIELD_MAP = {
    "destination_url": "destinationUrl",
    "destinationUrl": "destinationUrl",
    "code": "alias",
    "alias": "alias",
    "expires_at": "expiresOn",
    "expiresAt": "expiresOn",
    "max_clicks": "maxClicks",
    "maxClicks": "maxClicks",
    "password": "password",
    "email": "email",
}


def _first_validation_error(
    exc: ValidationError,
    field_map: dict[str, str],
) -> WorkspaceApiError:
    errors = exc.errors()
    first = errors[0] if errors else {}
    loc = first.get("loc", ())
    field = field_map.get(str(loc[0])) if loc else None
    message = str(first.get("msg", "Invalid value."))
    message = message.removeprefix("Value error, ")
    return WorkspaceApiError(422, message, field=field)


def compute_status(link: ShortLink) -> str:
    state = evaluate_link_state(
        is_active=link.is_active,
        expires_at=link.expires_at,
        max_clicks=link.max_clicks,
        click_count=link.click_count,
    )
    return STATUS_MAP[state]


def serialize_link(link: ShortLink) -> dict[str, Any]:
    created_at = as_utc(link.created_at or datetime.now(UTC)).isoformat()
    expires_at = (
        as_utc(link.expires_at).isoformat()
        if link.expires_at is not None
        else None
    )
    return {
        "id": str(link.id),
        "code": link.code,
        "alias": link.code,
        "shortUrl": analytics_service.short_url(link.code),
        "destinationUrl": link.destination_url,
        "clicks": link.click_count,
        "maxClicks": link.max_clicks,
        "expiresAt": expires_at,
        "status": compute_status(link),
        "createdAt": created_at,
    }


def _names_from_username(username: str) -> tuple[str, str]:
    parts = [p for p in re.split(r"[._\-]+", username) if p]
    first = parts[0].capitalize() if parts else "User"
    last = parts[1].capitalize() if len(parts) > 1 else ""
    return first, last


def serialize_user(
    user: User,
    *,
    first_name: str | None = None,
    last_name: str | None = None,
) -> dict[str, Any]:
    if first_name is None or last_name is None:
        derived_first, derived_last = _names_from_username(user.username)
        if first_name is None:
            first_name = derived_first
        if last_name is None:
            last_name = derived_last
    return {
        "id": str(user.id),
        "username": user.username,
        "email": user.email,
        "firstName": first_name,
        "lastName": last_name,
    }


def _clean_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _username_base(payload: WorkspaceRegisterRequest) -> str:
    first = _clean_token(payload.first_name)
    last = _clean_token(payload.last_name)
    local_part = _clean_token(payload.email.split("@")[0])
    base = f"{first}.{last}" if last else first
    if len(base) < 3:
        base = f"{base}{local_part}".strip(".")
    if len(base) < 3:
        base = "user"
    return base[:50].strip(".") or "user"


async def _unique_username(
    db: AsyncSession,
    base: str,
    explicit: bool,
) -> str:
    if explicit:
        if not (3 <= len(base) <= 50):
            raise WorkspaceApiError(
                422,
                "Username must be 3 to 50 characters.",
                field="username",
            )
        if await user_repository.get_user_by_username(db, base) is not None:
            raise WorkspaceApiError(
                409,
                "Username is already taken.",
                field="username",
            )
        return base

    candidate = base
    for index in range(2, 500):
        if await user_repository.get_user_by_username(db, candidate) is None:
            return candidate
        suffix = str(index)
        candidate = f"{base[: 50 - len(suffix)]}{suffix}"
    raise WorkspaceApiError(
        409, "Username is already taken.", field="username"
    )


async def register_workspace_user(
    db: AsyncSession,
    payload: WorkspaceRegisterRequest,
) -> tuple[User, str]:
    explicit_username = payload.username is not None and bool(
        payload.username.strip()
    )
    raw_base = (
        payload.username.strip()
        if explicit_username
        else _username_base(payload)
    )
    username = await _unique_username(db, raw_base, explicit_username)

    try:
        user_data = UserCreate(
            username=username,
            email=payload.email,
            password=payload.password,
        )
    except ValidationError as exc:
        raise _first_validation_error(exc, LINK_FIELD_MAP) from exc

    try:
        user = await auth_service.register_user(db, user_data)
    except ValueError as error:
        message = str(error)
        field = "email" if "email" in message.lower() else "username"
        raise WorkspaceApiError(409, message, field=field) from error

    access_token = create_access_token(subject=str(user.id))
    return user, access_token


async def login_workspace_user(
    db: AsyncSession,
    payload: WorkspaceLoginRequest,
) -> tuple[User, str]:
    try:
        user, token = await auth_service.login_user(
            db,
            UserLogin(email=payload.email, password=payload.password),
        )
    except ValueError as error:
        raise WorkspaceApiError(401, str(error)) from error
    return user, token


async def get_owned_link_ref(
    db: AsyncSession,
    ref: str,
    user: User,
) -> ShortLink:
    link: ShortLink | None = None
    try:
        link_uuid: UUID | None = UUID(str(ref))
    except (ValueError, TypeError, AttributeError):
        link_uuid = None
    if link_uuid is not None:
        link = await workspace_repository.get_link_by_id(db, link_uuid)
    if link is None:
        try:
            link = await link_service.get_owned_link(db, str(ref), user)
        except LinkNotFoundError as error:
            raise WorkspaceApiError(404, "Link not found.") from error
        except LinkForbiddenError as error:
            raise WorkspaceApiError(
                403,
                "You do not own this short link.",
            ) from error
        return link
    if link.user_id != user.id:
        raise WorkspaceApiError(403, "You do not own this short link.")
    return link


async def resolve_owned_link_id(
    db: AsyncSession,
    ref: str | None,
    user: User,
) -> UUID | None:
    if not ref:
        return None
    link = await get_owned_link_ref(db, ref, user)
    return link.id


async def check_alias_availability(
    db: AsyncSession,
    alias: str,
) -> dict[str, Any]:
    cleaned = alias.strip()
    try:
        validate_custom_code(cleaned or None)
    except ValueError as error:
        return {
            "alias": cleaned,
            "available": False,
            "reason": str(error),
        }
    existing = await link_repository.get_by_code(
        db, cleaned, include_deleted=True
    )
    return {
        "alias": cleaned,
        "available": existing is None,
        "reason": None if existing is None else "Alias is already in use.",
    }


async def list_workspace_links(
    db: AsyncSession,
    user: User,
) -> list[dict[str, Any]]:
    links = await workspace_repository.list_all_by_user(db, user.id)
    return [serialize_link(link) for link in links]


async def create_workspace_link(
    db: AsyncSession,
    user: User,
    payload: WorkspaceLinkCreateRequest,
) -> dict[str, Any]:
    try:
        data = ShortLinkCreate(
            destination_url=payload.destination_url.strip(),
            code=(payload.alias or "").strip() or None,
            expires_at=payload.expires_at,
            max_clicks=payload.max_clicks,
        )
    except ValidationError as exc:
        raise _first_validation_error(exc, LINK_FIELD_MAP) from exc

    try:
        link = await link_service.create_short_link(db, user, data)
    except ValueError as error:
        message = str(error)
        field = "alias" if "alias" in message.lower() else None
        raise WorkspaceApiError(409, message, field=field) from error
    except RuntimeError as error:
        raise WorkspaceApiError(503, str(error)) from error
    return serialize_link(link)


async def update_workspace_link(
    db: AsyncSession,
    link: ShortLink,
    payload: WorkspaceLinkUpdateRequest,
) -> dict[str, Any]:
    fields = payload.model_fields_set
    update_kwargs: dict[str, Any] = {}

    if "destination_url" in fields:
        if (
            payload.destination_url is None
            or not payload.destination_url.strip()
        ):
            raise WorkspaceApiError(
                422,
                "Destination URL is required.",
                field="destinationUrl",
            )
        update_kwargs["destination_url"] = payload.destination_url.strip()

    if "expires_at" in fields:
        update_kwargs["expires_at"] = payload.expires_at

    if "max_clicks" in fields:
        update_kwargs["max_clicks"] = payload.max_clicks

    if "status" in fields and payload.status is not None:
        normalized = payload.status.strip().upper()
        if normalized == "ACTIVE":
            update_kwargs["is_active"] = True
        elif normalized == "DISABLED":
            update_kwargs["is_active"] = False
        else:
            raise WorkspaceApiError(
                422,
                "Status must be ACTIVE or DISABLED.",
                field="status",
            )

    if "is_active" in fields and payload.is_active is not None:
        update_kwargs["is_active"] = payload.is_active

    new_code: str | None = None
    if "alias" in fields and payload.alias and payload.alias.strip():
        new_alias = payload.alias.strip()
        if new_alias != link.code:
            try:
                validate_custom_code(new_alias)
            except ValueError as error:
                raise WorkspaceApiError(
                    422, str(error), field="alias"
                ) from error
            existing = await link_repository.get_by_code(
                db, new_alias, include_deleted=True
            )
            if existing is not None and existing.id != link.id:
                raise WorkspaceApiError(
                    409,
                    "Alias is already in use.",
                    field="alias",
                )
            new_code = new_alias

    try:
        data = ShortLinkUpdate(**update_kwargs)
    except ValidationError as exc:
        raise _first_validation_error(exc, LINK_FIELD_MAP) from exc

    try:
        updated = await link_service.update_link(
            db, link, data, new_code=new_code
        )
    except ValueError as error:
        message = str(error)
        if "alias" in message.lower():
            raise WorkspaceApiError(409, message, field="alias") from error
        raise WorkspaceApiError(422, message, field="maxClicks") from error
    return serialize_link(updated)
