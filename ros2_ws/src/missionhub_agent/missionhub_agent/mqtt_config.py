import os

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class MQTTConfig:
    host: str
    port: int
    tls: bool
    ca_file: str | None
    username: str | None
    password: str | None = field(repr=False)
    keepalive: int = 60
    topic_prefix: str = "missionhub"

    @classmethod
    def from_env(cls, role):
        if role not in ("robot", "gateway"):
            raise ValueError("Invalid MQTT client role")

        mode = os.getenv("MISSIONHUB_MODE", "local")

        if mode == "local":
            return cls(
                host=os.getenv("MQTT_HOST", "127.0.0.1"),
                port=int(os.getenv("MQTT_PORT", "1883")),
                tls=False,
                ca_file=None,
                username=None,
                password=None,
            )

        if mode != "cloud":
            raise ValueError("Invalid MissionHub mode")

        prefix = f"MQTT_{role.upper()}"

        host = os.environ["MQTT_HOST"]
        username = os.environ[f"{prefix}_USERNAME"]
        password = os.environ[f"{prefix}_PASSWORD"]

        ca_file = Path(
            os.environ["MQTT_CA_FILE"]
        ).expanduser()

        if not ca_file.is_file():
            raise FileNotFoundError(ca_file)

        if not host or not username or not password:
            raise ValueError("Incomplete MQTT cloud configuration")

        return cls(
            host=host,
            port=int(os.getenv("MQTT_PORT", "8883")),
            tls=True,
            ca_file=str(ca_file),
            username=username,
            password=password,
            keepalive=int(
                os.getenv("MQTT_KEEPALIVE", "60")
            ),
            topic_prefix=os.getenv(
                "MQTT_TOPIC_PREFIX",
                "missionhub",
            ),
        )