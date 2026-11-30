from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from app.modules.missions.models import (
    MissionPriority,
    MissionStatus,
    MissionType,
)


class MissionBase(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    mission_type: MissionType
    priority: MissionPriority = MissionPriority.NORMAL
    parameters: dict[str, JsonValue] = Field(default_factory=dict)


class MissionCreate(MissionBase):
    pass


class MissionUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
    )
    priority: MissionPriority | None = None
    parameters: dict[str, JsonValue] | None = None

    @model_validator(mode="after")
    def validate_update(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")

        return self


class MissionResponse(MissionBase):
    model_config = ConfigDict(from_attributes=True)

    mission_id: UUID
    status: MissionStatus
    created_at: datetime
    updated_at: datetime

    assigned_robot_id: str | None = None
    progress: int = Field(default=0, ge=0, le=100)
    current_stage: str = ""
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: dict[str, JsonValue] | None = None


class MissionAssign(BaseModel):
    model_config = ConfigDict(extra="forbid")

    robot_id: str = Field(min_length=1, max_length=64)


class MissionExecution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    robot_id: str = Field(min_length=1, max_length=64)


class MissionProgress(MissionExecution):
    progress: int = Field(ge=0, le=100)
    current_stage: str = Field(default="", max_length=200)


class MissionResult(MissionExecution):
    result: dict[str, JsonValue] = Field(default_factory=dict)
