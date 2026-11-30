import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import get_settings
from app.main import app


@pytest.fixture
def mock_dynamodb(monkeypatch):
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

    monkeypatch.setattr(
        settings,
        "dynamodb_robots_table",
        "missionhub-test-robots",
    )

    monkeypatch.setenv(
        "AWS_EC2_METADATA_DISABLED",
        "true",
    )

    with mock_aws():
        yield boto3.resource(
            "dynamodb",
            region_name=settings.aws_region,
        )


def test_readiness_when_database_is_available(mock_dynamodb):
    mock_dynamodb.create_table(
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

    mock_dynamodb.create_table(
        TableName="missionhub-test-robots",
        KeySchema=[
            {
                "AttributeName": "robot_id",
                "KeyType": "HASH",
            }
        ],
        AttributeDefinitions=[
            {
                "AttributeName": "robot_id",
                "AttributeType": "S",
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )

    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "connected",
    }


def test_readiness_when_table_does_not_exist(mock_dynamodb):
    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 503


def test_liveness_when_table_does_not_exist(mock_dynamodb):
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
