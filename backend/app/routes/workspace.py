from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import get_db
from app.models.user import User
from app.routes.deps import get_current_user
from app.schemas.workspace import (
    WorkspaceLinkCreateRequest,
    WorkspaceLinkUpdateRequest,
    WorkspaceLoginRequest,
    WorkspaceRegisterRequest,
)
from app.services import link as link_service
from app.services import workspace as workspace_service
from app.services import workspace_analytics as workspace_analytics_service

router = APIRouter(
    prefix="/workspace",
    tags=["Workspace"],
)


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
async def workspace_register(
    payload: WorkspaceRegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    user, token = await workspace_service.register_workspace_user(db, payload)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": workspace_service.serialize_user(
            user,
            first_name=payload.first_name,
            last_name=payload.last_name,
        ),
    }


@router.post("/auth/login")
async def workspace_login(
    payload: WorkspaceLoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    user, token = await workspace_service.login_workspace_user(db, payload)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": workspace_service.serialize_user(user),
    }


@router.get("/auth/me")
async def workspace_me(user: Annotated[User, Depends(get_current_user)]):
    return workspace_service.serialize_user(user)


@router.get("/links/check-alias")
async def workspace_check_alias(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    alias: Annotated[str, Query(min_length=1, max_length=64)],
):
    return await workspace_service.check_alias_availability(db, alias)


@router.get("/links")
async def workspace_list_links(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    return await workspace_service.list_workspace_links(db, user)


@router.post("/links", status_code=status.HTTP_201_CREATED)
async def workspace_create_link(
    payload: WorkspaceLinkCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    return await workspace_service.create_workspace_link(db, user, payload)


@router.get("/links/{ref}")
async def workspace_get_link(
    ref: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    link = await workspace_service.get_owned_link_ref(db, ref, user)
    return workspace_service.serialize_link(link)


@router.patch("/links/{ref}")
async def workspace_update_link(
    ref: str,
    payload: WorkspaceLinkUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    link = await workspace_service.get_owned_link_ref(db, ref, user)
    return await workspace_service.update_workspace_link(db, link, payload)


@router.delete("/links/{ref}")
async def workspace_delete_link(
    ref: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    link = await workspace_service.get_owned_link_ref(db, ref, user)
    link_id = str(link.id)
    await link_service.delete_link(db, link)
    return {"deleted": True, "id": link_id}


@router.get("/analytics/summary")
async def workspace_analytics_summary(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    range_key: Annotated[str, Query(alias="range")] = "7d",
    link_id: str | None = None,
):
    return await workspace_analytics_service.get_summary(
        db,
        user,
        range_key=range_key,
        link_ref=link_id,
    )


@router.get("/analytics/timeseries")
async def workspace_analytics_timeseries(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    range_key: Annotated[str, Query(alias="range")] = "7d",
    group_by: str = "day",
    link_id: str | None = None,
):
    return await workspace_analytics_service.get_timeseries(
        db,
        user,
        range_key=range_key,
        group_by=group_by,
        link_ref=link_id,
    )


@router.get("/analytics/breakdown")
async def workspace_analytics_breakdown(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    dimension: str = Query(...),
    range_key: Annotated[str, Query(alias="range")] = "7d",
    link_id: str | None = None,
):
    return await workspace_analytics_service.get_breakdown(
        db,
        user,
        dimension=dimension,
        range_key=range_key,
        link_ref=link_id,
    )


@router.get("/analytics/top-links")
async def workspace_analytics_top_links(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    range_key: Annotated[str, Query(alias="range")] = "7d",
):
    return await workspace_analytics_service.get_top_links(
        db,
        user,
        range_key=range_key,
    )


@router.get("/analytics/recent-clicks")
async def workspace_analytics_recent_clicks(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    link_id: str | None = None,
):
    return await workspace_analytics_service.get_recent_clicks(
        db,
        user,
        limit=limit,
        link_ref=link_id,
    )
