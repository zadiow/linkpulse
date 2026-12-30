from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_user_by_id(
    db: AsyncSession,
    user_id: UUID,
) -> User | None:
    statement = select(User).where(User.id == user_id)
    return await db.scalar(statement)


async def get_user_by_email(
    db: AsyncSession,
    email: str,
) -> User | None:
    normalized = email.strip().lower()
    statement = select(User).where(func.lower(User.email) == normalized)
    return await db.scalar(statement)


async def get_user_by_username(
    db: AsyncSession,
    username: str,
) -> User | None:
    statement = select(User).where(User.username == username)
    return await db.scalar(statement)


async def create_user(
    db: AsyncSession,
    *,
    username: str,
    email: str,
    hashed_password: str,
) -> User:
    new_user = User(
        username=username,
        email=email.strip().lower(),
        hashed_password=hashed_password,
    )
    db.add(new_user)
    await db.flush()
    return new_user
