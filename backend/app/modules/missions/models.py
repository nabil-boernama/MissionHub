from datetime import UTC, datetime
from enum import IntEnum, StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MissionType(StrEnum):
    INSPECTION = "inspection"
    SURVEY = "survey"
    DELIVERY = "delivery"
    PATROL = "patrol"
    CUSTOM = "custom"


class MissionStatus(StrEnum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MissionPriority(IntEnum):
    LOWEST = 1
    LOW = 2
    NORMAL = 3
    HIGH = 4
    CRITICAL = 5


class Mission(BaseModel):
    mission_id: UUID = Field(default_factory=uuid4)

    name: str = Field(min_length=1, max_length=100)

    description: str = Field(default="", max_length=1000)

    mission_type: MissionType

    status: MissionStatus = MissionStatus.PENDING

    priority: MissionPriority = MissionPriority.NORMAL

    parameters: dict[str, Any] = Field(default_factory=dict)

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    assigned_robot_id: str | None = None
    progress: int = Field(default=0, ge=0, le=100)
    current_stage: str = ""
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: dict[str, Any] | None = None
