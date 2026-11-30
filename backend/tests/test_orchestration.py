import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import get_settings
from app.main import app


@pytest.fixture
def client(monkeypatch):
    settings = get_settings()

    monkeypatch.setattr(settings, "dynamodb_endpoint_url", None)
    monkeypatch.setattr(settings, "dynamodb_missions_table", "test-missions")
    monkeypatch.setattr(settings, "dynamodb_robots_table", "test-robots")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")

    with mock_aws():
        dynamodb = boto3.resource(
            "dynamodb",
            region_name=settings.aws_region,
        )

        for table, key in [
            ("test-missions", "mission_id"),
            ("test-robots", "robot_id"),
        ]:
            dynamodb.create_table(
                TableName=table,
                KeySchema=[{"AttributeName": key, "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": key, "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            )

        with TestClient(app) as test_client:
            yield test_client


def register_robot(client):
    response = client.post(
        "/robots",
        json={
            "robot_id": "robot-001",
            "name": "Virtual Robot",
            "robot_type": "drone",
            "capabilities": ["inspection", "survey"],
        },
    )

    assert response.status_code == 200
    return response.json()


def create_mission(client):
    response = client.post(
        "/missions",
        json={
            "name": "Inspection Mission",
            "mission_type": "inspection",
        },
    )

    assert response.status_code == 201
    return response.json()["mission_id"]


def test_robot_registration(client):
    robot = register_robot(client)

    assert robot["status"] == "online"
    assert robot["battery_level"] == 100
    assert len(client.get("/robots").json()) == 1


def test_robot_registration_is_idempotent(client):
    register_robot(client)
    register_robot(client)

    assert len(client.get("/robots").json()) == 1


def test_robot_heartbeat(client):
    register_robot(client)

    response = client.post(
        "/robots/robot-001/heartbeat",
        json={"battery_level": 85},
    )

    assert response.status_code == 200
    assert response.json()["battery_level"] == 85


def test_complete_mission_lifecycle(client):
    register_robot(client)
    mission_id = create_mission(client)

    base = f"/missions/{mission_id}"

    response = client.post(
        f"{base}/assign",
        json={"robot_id": "robot-001"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "assigned"

    response = client.get("/robots/robot-001/mission")

    assert response.json()["mission_id"] == mission_id

    response = client.post(
        f"{base}/start",
        json={"robot_id": "robot-001"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "running"

    response = client.post(
        f"{base}/progress",
        json={
            "robot_id": "robot-001",
            "progress": 50,
            "current_stage": "Inspecting target",
        },
    )

    assert response.status_code == 200
    assert response.json()["progress"] == 50

    response = client.post(
        f"{base}/complete",
        json={
            "robot_id": "robot-001",
            "result": {"success": True},
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["progress"] == 100

    assert client.get("/robots/robot-001/mission").json() is None


def test_invalid_state_transition(client):
    register_robot(client)
    mission_id = create_mission(client)

    response = client.post(
        f"/missions/{mission_id}/complete",
        json={"robot_id": "robot-001"},
    )

    assert response.status_code == 409


def test_wrong_robot_cannot_start_mission(client):
    register_robot(client)
    mission_id = create_mission(client)

    client.post(
        f"/missions/{mission_id}/assign",
        json={"robot_id": "robot-001"},
    )

    response = client.post(
        f"/missions/{mission_id}/start",
        json={"robot_id": "robot-002"},
    )

    assert response.status_code == 409


def test_progress_cannot_decrease(client):
    register_robot(client)
    mission_id = create_mission(client)
    base = f"/missions/{mission_id}"

    client.post(
        f"{base}/assign",
        json={"robot_id": "robot-001"},
    )

    client.post(
        f"{base}/start",
        json={"robot_id": "robot-001"},
    )

    response = client.post(
        f"{base}/progress",
        json={"robot_id": "robot-001", "progress": 50},
    )

    assert response.status_code == 200

    response = client.post(
        f"{base}/progress",
        json={"robot_id": "robot-001", "progress": 20},
    )

    assert response.status_code == 409


def test_failed_mission(client):
    register_robot(client)
    mission_id = create_mission(client)
    base = f"/missions/{mission_id}"

    client.post(
        f"{base}/assign",
        json={"robot_id": "robot-001"},
    )

    client.post(
        f"{base}/start",
        json={"robot_id": "robot-001"},
    )

    response = client.post(
        f"{base}/fail",
        json={
            "robot_id": "robot-001",
            "result": {"reason": "Simulation failure"},
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
