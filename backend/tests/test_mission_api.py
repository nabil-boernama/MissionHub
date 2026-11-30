from uuid import uuid4

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import get_settings
from app.main import app


@pytest.fixture
def client_and_table(monkeypatch):
    settings = get_settings()

    monkeypatch.setattr(
        settings,
        "dynamodb_endpoint_url",
        None,
    )

    monkeypatch.setattr(
        settings,
        "dynamodb_missions_table",
        "missionhub-test-missions",
    )

    monkeypatch.setenv(
        "AWS_EC2_METADATA_DISABLED",
        "true",
    )

    with mock_aws():
        dynamodb = boto3.resource(
            "dynamodb",
            region_name=settings.aws_region,
        )

        table = dynamodb.create_table(
            TableName="missionhub-test-missions",
            KeySchema=[
                {
                    "AttributeName": "mission_id",
                    "KeyType": "HASH",
                }
            ],
            AttributeDefinitions=[
                {
                    "AttributeName": "mission_id",
                    "AttributeType": "S",
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )

        with TestClient(app) as client:
            yield client, table


def create_mission(client):
    response = client.post(
        "/missions",
        json={
            "name": "Building Inspection",
            "mission_type": "inspection",
            "priority": 4,
            "parameters": {
                "altitude_m": 25.5,
                "capture_images": True,
            },
        },
    )

    assert response.status_code == 201

    return response.json()


def test_create_mission(client_and_table):
    client, table = client_and_table

    mission = create_mission(client)

    assert mission["status"] == "pending"
    assert mission["priority"] == 4
    assert mission["parameters"]["altitude_m"] == 25.5

    stored = table.get_item(Key={"mission_id": mission["mission_id"]})

    assert "Item" in stored


def test_get_mission(client_and_table):
    client, _ = client_and_table

    mission = create_mission(client)

    response = client.get(f"/missions/{mission['mission_id']}")

    assert response.status_code == 200
    assert response.json() == mission


def test_list_missions(client_and_table):
    client, _ = client_and_table

    create_mission(client)
    create_mission(client)

    response = client.get("/missions")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_update_mission(client_and_table):
    client, _ = client_and_table

    mission = create_mission(client)

    response = client.patch(
        f"/missions/{mission['mission_id']}",
        json={"priority": 5},
    )

    assert response.status_code == 200
    assert response.json()["priority"] == 5
    assert response.json()["name"] == mission["name"]


def test_delete_mission(client_and_table):
    client, _ = client_and_table

    mission = create_mission(client)
    url = f"/missions/{mission['mission_id']}"

    response = client.delete(url)

    assert response.status_code == 204
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_missing_mission(client_and_table, method):
    client, _ = client_and_table

    url = f"/missions/{uuid4()}"

    if method == "PATCH":
        response = client.patch(
            url,
            json={"priority": 5},
        )
    else:
        response = client.request(method, url)

    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "", "mission_type": "inspection"},
        {"name": "   ", "mission_type": "inspection"},
        {"name": "Mission", "mission_type": "invalid"},
        {"name": "Mission", "mission_type": "survey", "priority": 10},
        {"name": "Mission", "mission_type": "survey", "status": "completed"},
    ],
)
def test_invalid_create_request(client_and_table, payload):
    client, _ = client_and_table

    response = client.post(
        "/missions",
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": None},
        {"priority": None},
        {"status": "completed"},
        {"mission_type": "delivery"},
    ],
)
def test_invalid_update_request(client_and_table, payload):
    client, _ = client_and_table

    mission = create_mission(client)

    response = client.patch(
        f"/missions/{mission['mission_id']}",
        json=payload,
    )

    assert response.status_code == 422


def test_running_mission_cannot_be_modified(client_and_table):
    client, table = client_and_table

    mission = create_mission(client)

    table.update_item(
        Key={"mission_id": mission["mission_id"]},
        UpdateExpression="SET #status = :running",
        ExpressionAttributeNames={
            "#status": "status",
        },
        ExpressionAttributeValues={
            ":running": "running",
        },
    )

    url = f"/missions/{mission['mission_id']}"

    update_response = client.patch(
        url,
        json={"priority": 5},
    )

    delete_response = client.delete(url)

    assert update_response.status_code == 409
    assert delete_response.status_code == 409
