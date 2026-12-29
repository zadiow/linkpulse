from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.models.click import Click
from app.models.short_link import ShortLink


async def get_link_by_id(
    db: AsyncSession,
    link_id: UUID,
) -> ShortLink | None:
    statement = select(ShortLink).where(
        ShortLink.id == link_id,
        ShortLink.deleted_at.is_(None),
    )
    return await db.scalar(statement)


async def list_all_by_user(
    db: AsyncSession,
    user_id: UUID,
) -> list[ShortLink]:
    statement = (
        select(ShortLink)
        .where(
            ShortLink.user_id == user_id,
            ShortLink.deleted_at.is_(None),
        )
        .order_by(ShortLink.created_at.desc(), ShortLink.code.asc())
    )
    return list((await db.scalars(statement)).all())


async def count_clicks(
    db: AsyncSession,
    user_id: UUID,
    *,
    since: datetime,
    until: datetime,
    link_id: UUID | None = None,
) -> int:
    statement = (
        select(func.count(Click.id))
        .select_from(Click)
        .join(ShortLink, Click.link_id == ShortLink.id)
        .where(
            ShortLink.user_id == user_id,
            ShortLink.deleted_at.is_(None),
            Click.clicked_at >= since,
            Click.clicked_at <= until,
        )
    )
    if link_id is not None:
        statement = statement.where(Click.link_id == link_id)
    return int(await db.scalar(statement) or 0)


async def list_click_timestamps(
    db: AsyncSession,
    user_id: UUID,
    *,
    since: datetime,
    until: datetime,
    link_id: UUID | None = None,
) -> list[datetime]:
    statement = (
        select(Click.clicked_at)
        .select_from(Click)
        .join(ShortLink, Click.link_id == ShortLink.id)
        .where(
            ShortLink.user_id == user_id,
            ShortLink.deleted_at.is_(None),
            Click.clicked_at >= since,
            Click.clicked_at <= until,
        )
    )
    if link_id is not None:
        statement = statement.where(Click.link_id == link_id)
    return list((await db.scalars(statement)).all())


async def count_by_column(
    db: AsyncSession,
    user_id: UUID,
    column: InstrumentedAttribute,
    *,
    since: datetime,
    until: datetime,
    link_id: UUID | None = None,
) -> list[tuple[str | None, int]]:
    statement = (
        select(column, func.count(Click.id))
        .select_from(Click)
        .join(ShortLink, Click.link_id == ShortLink.id)
        .where(
            ShortLink.user_id == user_id,
            ShortLink.deleted_at.is_(None),
            Click.clicked_at >= since,
            Click.clicked_at <= until,
        )
        .group_by(column)
    )
    if link_id is not None:
        statement = statement.where(Click.link_id == link_id)
    result = await db.execute(statement)
    return [(row[0], int(row[1])) for row in result]


async def count_clicks_by_link(
    db: AsyncSession,
    user_id: UUID,
    *,
    since: datetime,
    until: datetime,
) -> dict[UUID, int]:
    statement = (
        select(Click.link_id, func.count(Click.id))
        .select_from(Click)
        .join(ShortLink, Click.link_id == ShortLink.id)
        .where(
            ShortLink.user_id == user_id,
            ShortLink.deleted_at.is_(None),
            Click.clicked_at >= since,
            Click.clicked_at <= until,
        )
        .group_by(Click.link_id)
    )
    result = await db.execute(statement)
    return {row[0]: int(row[1]) for row in result}


async def list_recent_clicks(
    db: AsyncSession,
    user_id: UUID,
    *,
    limit: int,
    link_id: UUID | None = None,
) -> list[tuple[Click, ShortLink]]:
    statement = (
        select(Click, ShortLink)
        .join(ShortLink, Click.link_id == ShortLink.id)
        .where(
            ShortLink.user_id == user_id,
            ShortLink.deleted_at.is_(None),
        )
        .order_by(Click.clicked_at.desc())
        .limit(limit)
    )
    if link_id is not None:
        statement = statement.where(Click.link_id == link_id)
    result = await db.execute(statement)
    return [(row[0], row[1]) for row in result]
