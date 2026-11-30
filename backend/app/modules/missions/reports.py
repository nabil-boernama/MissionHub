import json
import logging

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings
from app.modules.missions.models import Mission

logger = logging.getLogger(__name__)


class MissionReportService:
    def __init__(self):
        self.settings = get_settings()

    @staticmethod
    def object_key(mission_id) -> str:
        return f"missions/{mission_id}/result.json"

    @staticmethod
    def generate(mission: Mission) -> dict:
        return {
            "report_version": "1.0",
            "application": "MissionHub",
            "mission": mission.model_dump(mode="json"),
        }

    def get_client(self):
        return boto3.client(
            "s3",
            region_name=self.settings.aws_region,
            config=Config(
                connect_timeout=2,
                read_timeout=3,
                retries={
                    "mode": "standard",
                    "total_max_attempts": 1,
                },
            ),
        )

    def save(self, mission: Mission) -> dict:
        report = self.generate(mission)

        if not self.settings.s3_results_bucket:
            return report

        self.get_client().put_object(
            Bucket=self.settings.s3_results_bucket,
            Key=self.object_key(mission.mission_id),
            Body=json.dumps(report, indent=2).encode("utf-8"),
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )

        logger.info(
            "Mission report stored: %s",
            mission.mission_id,
        )

        return report

    def save_safely(self, mission: Mission) -> None:
        try:
            self.save(mission)
        except (BotoCoreError, ClientError):
            logger.exception(
                "Failed to store mission report: %s",
                mission.mission_id,
            )

    def download(self, mission: Mission) -> dict:
        if not self.settings.s3_results_bucket:
            return self.generate(mission)

        response = self.get_client().get_object(
            Bucket=self.settings.s3_results_bucket,
            Key=self.object_key(mission.mission_id),
        )

        with response["Body"] as body:
            return json.loads(body.read())
