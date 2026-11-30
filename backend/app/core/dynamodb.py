import boto3
from botocore.config import Config

from app.core.config import get_settings


def get_dynamodb_resource():
    settings = get_settings()

    config = Config(
        connect_timeout=3,
        read_timeout=5,
        retries={
            "mode": "standard",
            "total_max_attempts": 3,
        },
    )

    session = boto3.session.Session()

    if settings.dynamodb_endpoint_url:
        return session.resource(
            "dynamodb",
            endpoint_url=settings.dynamodb_endpoint_url,
            region_name=settings.aws_region,
            aws_access_key_id="localdev",
            aws_secret_access_key="localdev",
            config=config,
        )

    return session.resource(
        "dynamodb",
        region_name=settings.aws_region,
        config=config,
    )


def get_missions_table():
    settings = get_settings()
    dynamodb = get_dynamodb_resource()

    return dynamodb.Table(settings.dynamodb_missions_table)


def get_robots_table():
    settings = get_settings()
    dynamodb = get_dynamodb_resource()
    return dynamodb.Table(settings.dynamodb_robots_table)
