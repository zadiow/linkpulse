from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.core.link_policy import as_utc
from app.core.workspace_errors import WorkspaceApiError
from app.models.click import Click
from app.models.short_link import ShortLink
from app.models.user import User
from app.repositories import workspace as workspace_repository
from app.services.workspace import compute_status, resolve_owned_link_id

RANGE_DURATIONS = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "90d": timedelta(days=90),
}

COUNTRY_CODES = {
    "united states": "US",
    "united states of america": "US",
    "united kingdom": "GB",
    "france": "FR",
    "germany": "DE",
    "spain": "ES",
    "italy": "IT",
    "canada": "CA",
    "brazil": "BR",
    "japan": "JP",
    "india": "IN",
    "china": "CN",
    "australia": "AU",
    "mexico": "MX",
    "netherlands": "NL",
    "belgium": "BE",
    "switzerland": "CH",
    "sweden": "SE",
    "norway": "NO",
    "denmark": "DK",
    "finland": "FI",
    "ireland": "IE",
    "portugal": "PT",
    "poland": "PL",
    "austria": "AT",
    "morocco": "MA",
    "algeria": "DZ",
    "tunisia": "TN",
    "senegal": "SN",
    "cameroon": "CM",
    "ivory coast": "CI",
    "côte d'ivoire": "CI",
    "nigeria": "NG",
    "kenya": "KE",
    "egypt": "EG",
    "south africa": "ZA",
    "turkey": "TR",
    "türkiye": "TR",
    "united arab emirates": "AE",
    "saudi arabia": "SA",
    "israel": "IL",
    "singapore": "SG",
    "indonesia": "ID",
    "philippines": "PH",
    "vietnam": "VN",
    "viet nam": "VN",
    "south korea": "KR",
    "korea, republic of": "KR",
    "argentina": "AR",
    "chile": "CL",
    "colombia": "CO",
    "peru": "PE",
    "russia": "RU",
    "russian federation": "RU",
    "ukraine": "UA",
    "pakistan": "PK",
    "bangladesh": "BD",
    "thailand": "TH",
    "malaysia": "MY",
    "hong kong": "HK",
    "taiwan": "TW",
    "new zealand": "NZ",
    "romania": "RO",
    "czechia": "CZ",
    "czech republic": "CZ",
    "hungary": "HU",
    "greece": "GR",
    "bulgaria": "BG",
    "serbia": "RS",
    "croatia": "HR",
    "luxembourg": "LU",
}

SOCIAL_REFERRERS = {
    "t.co": "X / Twitter",
    "twitter.com": "X / Twitter",
    "x.com": "X / Twitter",
    "linkedin.com": "LinkedIn",
    "lnkd.in": "LinkedIn",
    "github.com": "GitHub",
    "facebook.com": "Facebook",
    "instagram.com": "Instagram",
    "reddit.com": "Reddit",
    "youtube.com": "YouTube",
    "newsletter": "Newsletter",
}

DEVICE_LABELS = {
    "desktop": "Desktop",
    "mobile": "Mobile",
    "tablet": "Tablet",
    "bot": "Bot",
    "other": "Other",
    "unknown": "Unknown",
}

DIMENSION_COLUMNS: dict[str, InstrumentedAttribute] = {
    "browser": Click.browser,
    "os": Click.os,
    "device": Click.device_type,
    "country": Click.country,
    "referrer": Click.referrer,
}


def country_code(name: str | None) -> str:
    if not name:
        return ""
    cleaned = name.strip()
    if len(cleaned) == 2 and cleaned.isalpha():
        return cleaned.upper()
    return COUNTRY_CODES.get(cleaned.lower(), "")


def country_flag(name: str | None) -> str:
    code = country_code(name)
    if len(code) != 2:
        return "🌍"
    return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in code)


def _device_label(value: str | None) -> str:
    if not value or not value.strip():
        return "Unknown"
    key = value.strip().lower()
    return DEVICE_LABELS.get(key, key.capitalize())


def _referrer_label(value: str | None) -> str:
    if not value or not value.strip() or value.strip().lower() == "direct":
        return "Direct"
    raw = value.strip()
    candidate = (
        raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
    )
    try:
        host = urlsplit(candidate).netloc.lower().split(":")[0]
    except ValueError:
        host = raw.lower()
    if not host:
        return "Direct"
    host = host.removeprefix("www.")
    for domain, label in SOCIAL_REFERRERS.items():
        if host == domain or host.endswith(f".{domain}"):
            return label
    return host


def _range_duration(range_key: str | None) -> tuple[str, timedelta]:
    key = (range_key or "7d").lower()
    return key, RANGE_DURATIONS.get(key, RANGE_DURATIONS["7d"])


async def get_summary(
    db: AsyncSession,
    user: User,
    *,
    range_key: str = "7d",
    link_ref: str | None = None,
) -> dict[str, Any]:
    links = await workspace_repository.list_all_by_user(db, user.id)
    link_id = await resolve_owned_link_id(db, link_ref, user)
    if link_id is not None:
        links = [link for link in links if link.id == link_id]

    now = datetime.now(UTC)
    _, duration = _range_duration(range_key)
    start = now - duration

    total_clicks = await workspace_repository.count_clicks(
        db, user.id, since=start, until=now, link_id=link_id
    )
    prev_clicks = await workspace_repository.count_clicks(
        db, user.id, since=start - duration, until=start, link_id=link_id
    )
    if prev_clicks > 0:
        change_pct = round((total_clicks - prev_clicks) / prev_clicks * 100, 1)
    else:
        change_pct = 0.0 if total_clicks == 0 else 100.0

    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    clicks_today = await workspace_repository.count_clicks(
        db, user.id, since=today_start, until=now, link_id=link_id
    )

    active_links = sum(1 for link in links if compute_status(link) == "ACTIVE")
    horizon = now + timedelta(days=7)
    expiring_soon = sum(
        1
        for link in links
        if link.expires_at is not None
        and compute_status(link) == "ACTIVE"
        and now < as_utc(link.expires_at) <= horizon
    )
    has_any_clicks = total_clicks > 0 or any(
        link.click_count > 0 for link in links
    )

    return {
        "totalClicks": total_clicks,
        "changePct": change_pct,
        "activeLinks": active_links,
        "clicksToday": clicks_today,
        "expiringSoon": expiring_soon,
        "hasAnyClicks": has_any_clicks,
    }


async def get_timeseries(
    db: AsyncSession,
    user: User,
    *,
    range_key: str = "7d",
    group_by: str = "day",
    link_ref: str | None = None,
) -> list[dict[str, Any]]:
    link_id = await resolve_owned_link_id(db, link_ref, user)
    key, _ = _range_duration(range_key)
    now = datetime.now(UTC)

    if group_by == "hour":
        count = 24
        step = timedelta(hours=1)
        anchor = now.replace(minute=0, second=0, microsecond=0)
        starts = [anchor - step * (count - 1 - i) for i in range(count)]
        labels = [f"{start.hour:02d}:00" for start in starts]
    else:
        days = {"24h": 1, "7d": 7, "30d": 30, "90d": 90}.get(key, 7)
        count = days
        step = timedelta(days=1)
        anchor = now.replace(hour=0, minute=0, second=0, microsecond=0)
        starts = [anchor - step * (count - 1 - i) for i in range(count)]
        labels = [f"{start.strftime('%b')} {start.day}" for start in starts]

    timestamps = await workspace_repository.list_click_timestamps(
        db,
        user.id,
        since=starts[0],
        until=now,
        link_id=link_id,
    )
    buckets = [0] * count
    step_seconds = step.total_seconds()
    for ts in timestamps:
        index = int((as_utc(ts) - starts[0]).total_seconds() // step_seconds)
        if 0 <= index < count:
            buckets[index] += 1

    return [{"label": labels[i], "clicks": buckets[i]} for i in range(count)]


async def get_breakdown(
    db: AsyncSession,
    user: User,
    *,
    dimension: str,
    range_key: str = "7d",
    link_ref: str | None = None,
) -> list[dict[str, Any]]:
    column = DIMENSION_COLUMNS.get(dimension)
    if column is None:
        raise WorkspaceApiError(422, "Unsupported breakdown dimension.")

    link_id = await resolve_owned_link_id(db, link_ref, user)
    _, duration = _range_duration(range_key)
    now = datetime.now(UTC)
    rows = await workspace_repository.count_by_column(
        db,
        user.id,
        column,
        since=now - duration,
        until=now,
        link_id=link_id,
    )

    aggregated: dict[str, int] = {}
    for raw_value, count in rows:
        if dimension == "device":
            label = _device_label(raw_value)
        elif dimension == "referrer":
            label = _referrer_label(raw_value)
        else:
            label = (
                raw_value.strip()
                if raw_value and raw_value.strip()
                else "Unknown"
            )
        aggregated[label] = aggregated.get(label, 0) + count

    ordered = sorted(aggregated.items(), key=lambda item: (-item[1], item[0]))[
        :8
    ]
    result: list[dict[str, Any]] = []
    for label, value in ordered:
        entry: dict[str, Any] = {"name": label, "value": value}
        if dimension == "country":
            entry["code"] = country_code(label)
            entry["flag"] = country_flag(label)
        result.append(entry)
    return result


async def get_top_links(
    db: AsyncSession,
    user: User,
    *,
    range_key: str = "7d",
) -> list[dict[str, Any]]:
    links = await workspace_repository.list_all_by_user(db, user.id)
    _, duration = _range_duration(range_key)
    now = datetime.now(UTC)
    counts = await workspace_repository.count_clicks_by_link(
        db, user.id, since=now - duration, until=now
    )

    ranked = sorted(
        links,
        key=lambda link: (counts.get(link.id, 0), link.click_count),
        reverse=True,
    )[:6]
    return [
        {
            "id": str(link.id),
            "alias": link.code,
            "destinationUrl": link.destination_url,
            "clicks": counts.get(link.id, 0),
            "status": compute_status(link),
        }
        for link in ranked
    ]


async def get_recent_clicks(
    db: AsyncSession,
    user: User,
    *,
    limit: int = 10,
    link_ref: str | None = None,
) -> list[dict[str, Any]]:
    link_id = await resolve_owned_link_id(db, link_ref, user)
    safe_limit = max(1, min(limit, 100))
    rows: list[tuple[Click, ShortLink]] = (
        await workspace_repository.list_recent_clicks(
            db, user.id, limit=safe_limit, link_id=link_id
        )
    )
    return [
        {
            "id": str(click.id),
            "linkId": str(link.id),
            "alias": link.code,
            "timestamp": as_utc(click.clicked_at).isoformat(),
            "country": click.country or "Unknown",
            "flag": country_flag(click.country),
            "browser": click.browser or "Unknown",
            "device": _device_label(click.device_type),
            "referrer": _referrer_label(click.referrer),
        }
        for click, link in rows
    ]
