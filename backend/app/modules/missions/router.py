from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response

from app.core.dynamodb import get_missions_table
from app.modules.missions.exceptions import (
    MissionConflictError,
    MissionNotFoundError,
)
from app.modules.missions.repository import MissionRepository
from app.modules.missions.schemas import (
    MissionCreate,
    MissionResponse,
    MissionUpdate,
)
from app.modules.missions.service import MissionService

router = APIRouter(
    prefix="/missions",
    tags=["Missions"],
)


def get_mission_service() -> MissionService:
    repository = MissionRepository(get_missions_table())
    return MissionService(repository)


ServiceDependency = Annotated[
    MissionService,
    Depends(get_mission_service),
]


@router.post(
    "",
    response_model=MissionResponse,
    status_code=201,
)
def create_mission(
    data: MissionCreate,
    service: ServiceDependency,
):
    try:
        return service.create(data)

    except MissionConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc


@router.get(
    "",
    response_model=list[MissionResponse],
)
def list_missions(service: ServiceDependency):
    return service.list_all()


@router.get(
    "/{mission_id}",
    response_model=MissionResponse,
)
def get_mission(
    mission_id: UUID,
    service: ServiceDependency,
):
    try:
        return service.get(mission_id)

    except MissionNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{mission_id}",
    response_model=MissionResponse,
)
def update_mission(
    mission_id: UUID,
    data: MissionUpdate,
    service: ServiceDependency,
):
    try:
        return service.update(mission_id, data)

    except MissionNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except MissionConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{mission_id}",
    status_code=204,
    response_class=Response,
)
def delete_mission(
    mission_id: UUID,
    service: ServiceDependency,
):
    try:
        service.delete(mission_id)

    except MissionNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except MissionConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return Response(status_code=204)
