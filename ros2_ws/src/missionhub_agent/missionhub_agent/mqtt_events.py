import re

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


PROTOCOL_VERSION = 1


class EventType(StrEnum):
    MISSION_OFFER = "mission.offer"
    MISSION_ACK = "mission.ack"
    MISSION_START = "mission.start"
    MISSION_PROGRESS = "mission.progress"
    MISSION_RESULT = "mission.result"
    RESULT_ACK = "mission.result_ack"
    ROBOT_HEARTBEAT = "robot.heartbeat"


@dataclass(frozen=True)
class MQTTTopics:
    robot_id: str
    prefix: str = "missionhub"

    def __post_init__(self):
        if not re.fullmatch(
            r"[a-zA-Z0-9_-]+",
            self.robot_id,
        ):
            raise ValueError("Invalid robot ID")

        if not self.prefix or any(
            char in self.prefix for char in ("+", "#", "\x00")
        ):
            raise ValueError("Invalid MQTT topic prefix")

    @property
    def base(self):
        return (
            f"{self.prefix.rstrip('/')}/v1"
            f"/robots/{self.robot_id}"
        )

    @property
    def commands(self):
        return f"{self.base}/commands"

    @property
    def heartbeat(self):
        return f"{self.base}/heartbeat"

    @property
    def ack(self):
        return f"{self.base}/ack"

    @property
    def progress(self):
        return f"{self.base}/progress"

    @property
    def result(self):
        return f"{self.base}/result"

    @classmethod
    def gateway_subscriptions(cls, prefix="missionhub"):
        base = f"{prefix.rstrip('/')}/v1/robots/+"

        return [
            (f"{base}/heartbeat", 0),
            (f"{base}/ack", 1),
            (f"{base}/progress", 0),
            (f"{base}/result", 1),
        ]


@dataclass
class MQTTEvent:
    event_type: EventType
    robot_id: str
    payload: dict

    mission_id: str | None = None
    correlation_id: str | None = None

    event_id: str = field(
        default_factory=lambda: str(uuid4())
    )

    timestamp: str = field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )

    version: int = PROTOCOL_VERSION

    def __post_init__(self):
        self.validate()

    def validate(self):
        if self.version != PROTOCOL_VERSION:
            raise ValueError("Unsupported protocol version")

        if not isinstance(self.event_type, EventType):
            raise ValueError("Invalid event type")

        MQTTTopics(self.robot_id)

        UUID(self.event_id)

        if self.correlation_id is not None:
            UUID(self.correlation_id)

        timestamp = datetime.fromisoformat(self.timestamp)

        if timestamp.tzinfo is None:
            raise ValueError("Timestamp must be timezone-aware")

        if not isinstance(self.payload, dict):
            raise ValueError("Payload must be a dictionary")

        if self.event_type != EventType.ROBOT_HEARTBEAT:
            if self.mission_id is None:
                raise ValueError("Mission ID is required")

            UUID(self.mission_id)

    def to_dict(self):
        return {
            "version": self.version,
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "robot_id": self.robot_id,
            "mission_id": self.mission_id,
            "correlation_id": self.correlation_id,
            "timestamp": self.timestamp,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            version=data["version"],
            event_id=data["event_id"],
            event_type=EventType(data["event_type"]),
            robot_id=data["robot_id"],
            mission_id=data.get("mission_id"),
            correlation_id=data.get("correlation_id"),
            timestamp=data["timestamp"],
            payload=data["payload"],
        )