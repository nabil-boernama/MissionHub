import logging
import sys
import threading

from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "ros2_ws/src/missionhub_agent"),
)

from missionhub_agent.mqtt_config import MQTTConfig
from missionhub_agent.mqtt_client import MissionHubMQTTClient


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)


def main():
    gateway_config = MQTTConfig.from_env("gateway")
    robot_config = MQTTConfig.from_env("robot")

    test_id = uuid4().hex[:12]

    topic = (
        f"{gateway_config.topic_prefix}"
        f"/smoke-test/{test_id}"
    )

    received = threading.Event()

    expected = {
        "robot_id": "robot-001",
        "status": "online",
        "battery_level": 95,
    }

    def on_message(received_topic, payload):
        if (
            received_topic == topic
            and payload == expected
        ):
            print(f"Received: {payload}")
            received.set()

    gateway = MissionHubMQTTClient(
        config=gateway_config,
        client_id=f"gateway-test-{test_id}",
        on_message=on_message,
        subscriptions=[(topic, 1)],
    )

    robot = MissionHubMQTTClient(
        config=robot_config,
        client_id=f"robot-test-{test_id}",
    )

    try:
        gateway.start()
        print("[OK] Gateway connected and subscribed")

        robot.start()
        print("[OK] Robot connected")

        info = robot.publish(
            topic,
            expected,
            qos=1,
        )

        info.wait_for_publish(timeout=10)

        if not info.is_published():
            raise TimeoutError("Publish acknowledgement timed out")

        print("[OK] Broker acknowledged publication")

        if not received.wait(10):
            raise TimeoutError("Message was not received")

        print("[OK] Message received and validated")
        print("\nMQTT smoke test passed")

    finally:
        robot.stop()
        gateway.stop()


if __name__ == "__main__":
    main()