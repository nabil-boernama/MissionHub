from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.missions.models import MissionType


class RobotRegister(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    robot_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    name: str = Field(min_length=1, max_length=100)
    robot_type: str = Field(min_length=1, max_length=50)
    capabilities: list[MissionType] = Field(min_length=1)


class RobotHeartbeat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    battery_level: int = Field(ge=0, le=100)


class Robot(RobotRegister):
    battery_level: int = Field(default=100, ge=0, le=100)
    registered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_seen: datetime = Field(default_factory=lambda: datetime.now(UTC))


class RobotResponse(Robot):
    status: Literal["online", "offline"]

    @classmethod
    def from_robot(cls, robot: Robot):
        age = (datetime.now(UTC) - robot.last_seen).total_seconds()

        return cls(
            **robot.model_dump(),
            status="online" if age <= 30 else "offline",
        )
