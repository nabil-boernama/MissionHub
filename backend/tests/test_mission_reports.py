import json

import boto3
import pytest
from moto import mock_aws

from app.core.config import get_settings
from app.modules.missions.models import Mission
from app.modules.missions.reports import MissionReportService


@pytest.fixture
def mission():
    return Mission(
        name="Inspection Mission",
        mission_type="inspection",
        status="completed",
        progress=100,
        assigned_robot_id="robot-001",
        result={
            "success": True,
            "simulated": True,
        },
    )


def test_generate_local_report(monkeypatch, mission):
    monkeypatch.setattr(
        get_settings(),
        "s3_results_bucket",
        None,
    )

    report = MissionReportService().save(mission)

    assert report["application"] == "MissionHub"
    assert report["mission"]["status"] == "completed"
    assert report["mission"]["progress"] == 100


@mock_aws
def test_s3_report_storage(monkeypatch, mission):
    settings = get_settings()

    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(
        settings,
        "s3_results_bucket",
        "missionhub-test-results",
    )

    s3 = boto3.client("s3", region_name="us-east-1")

    s3.create_bucket(Bucket=settings.s3_results_bucket)

    service = MissionReportService()

    service.save(mission)

    response = s3.get_object(
        Bucket=settings.s3_results_bucket,
        Key=service.object_key(mission.mission_id),
    )

    report = json.loads(response["Body"].read())

    assert report["mission"]["progress"] == 100
    assert report["mission"]["result"]["success"] is True
    assert response["ServerSideEncryption"] == "AES256"


@mock_aws
def test_download_report(monkeypatch, mission):
    settings = get_settings()

    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    monkeypatch.setattr(
        settings,
        "s3_results_bucket",
        "missionhub-test-results",
    )

    s3 = boto3.client("s3", region_name="us-east-1")

    s3.create_bucket(Bucket=settings.s3_results_bucket)

    service = MissionReportService()

    expected = service.save(mission)
    downloaded = service.download(mission)

    assert downloaded == expected


@mock_aws
def test_storage_failure_does_not_raise(monkeypatch, mission):
    monkeypatch.setattr(
        get_settings(),
        "s3_results_bucket",
        "nonexistent-test-bucket",
    )

    MissionReportService().save_safely(mission)
