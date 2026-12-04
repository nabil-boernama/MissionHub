import sys

from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "ros2_ws/src/missionhub_agent"),
)

from missionhub_agent.mqtt_events import (
    EventType,
    MQTTEvent,
    MQTTTopics,
)


topics = MQTTTopics("robot-001")

assert topics.commands == (
    "missionhub/v1/robots/robot-001/commands"
)

assert topics.progress == (
    "missionhub/v1/robots/robot-001/progress"
)

print("[OK] Topic generation")

event = MQTTEvent(
    event_type=EventType.MISSION_PROGRESS,
    robot_id="robot-001",
    mission_id=str(uuid4()),
    payload={
        "progress": 50,
        "current_stage": "Executing inspection",
    },
)

restored = MQTTEvent.from_dict(event.to_dict())

assert restored == event

print("[OK] Event serialization")
print("[OK] Event deserialization")

data = event.to_dict()
data["version"] = 999

try:
    MQTTEvent.from_dict(data)
except ValueError:
    print("[OK] Unsupported version rejected")
else:
    raise AssertionError("Invalid version accepted")

try:
    MQTTTopics("robot/+")
except ValueError:
    print("[OK] Invalid robot ID rejected")
else:
    raise AssertionError("Invalid robot ID accepted")

try:
    MQTTEvent(
        event_type=EventType.MISSION_RESULT,
        robot_id="robot-001",
        payload={"success": True},
    )
except ValueError:
    print("[OK] Missing mission ID rejected")
else:
    raise AssertionError("Missing mission ID accepted")

print("\nMQTT event protocol tests passed")