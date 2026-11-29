from datetime import UTC

import pytest
from pydantic import ValidationError

from app.modules.missions.models import (
    Mission,
    MissionPriority,
    MissionStatus,
    MissionType,
)


def test_create_mission():
    mission = Mission(
        name="Building Inspection",
        mission_type=MissionType.INSPECTION,
    )

    assert mission.name == "Building Inspection"
    assert mission.mission_type == MissionType.INSPECTION
    assert mission.status == MissionStatus.PENDING
    assert mission.priority == MissionPriority.NORMAL
    assert mission.parameters == {}


def test_mission_id_is_unique():
    first = Mission(
        name="Mission A",
        mission_type=MissionType.SURVEY,
    )

    second = Mission(
        name="Mission B",
        mission_type=MissionType.SURVEY,
    )

    assert first.mission_id != second.mission_id


def test_mission_timestamps_use_utc():
    mission = Mission(
        name="Patrol Mission",
        mission_type=MissionType.PATROL,
    )

    assert mission.created_at.tzinfo == UTC
    assert mission.updated_at.tzinfo == UTC


def test_invalid_mission_name():
    with pytest.raises(ValidationError):
        Mission(
            name="",
            mission_type=MissionType.INSPECTION,
        )


def test_invalid_mission_type():
    with pytest.raises(ValidationError):
        Mission(
            name="Invalid Mission",
            mission_type="unknown",
        )


def test_invalid_mission_priority():
    with pytest.raises(ValidationError):
        Mission(
            name="Invalid Priority",
            mission_type=MissionType.INSPECTION,
            priority=10,
        )


def test_mission_parameters_are_independent():
    first = Mission(
        name="Mission A",
        mission_type=MissionType.CUSTOM,
    )

    second = Mission(
        name="Mission B",
        mission_type=MissionType.CUSTOM,
    )

    first.parameters["altitude"] = 30

    assert second.parameters == {}


def test_mission_serialization():
    mission = Mission(
        name="Survey Mission",
        mission_type=MissionType.SURVEY,
    )

    data = mission.model_dump(mode="json")

    assert isinstance(data["mission_id"], str)
    assert isinstance(data["created_at"], str)
    assert data["mission_type"] == "survey"
    assert data["status"] == "pending"
    assert data["priority"] == 3
