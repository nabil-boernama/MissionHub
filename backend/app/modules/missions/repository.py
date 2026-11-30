from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from botocore.exceptions import ClientError

from app.modules.missions.exceptions import (
    MissionConflictError,
    MissionNotFoundError,
)
from app.modules.missions.models import Mission


def to_dynamodb(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))

    if isinstance(value, dict):
        return {key: to_dynamodb(item) for key, item in value.items()}

    if isinstance(value, list):
        return [to_dynamodb(item) for item in value]

    return value


def from_dynamodb(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)

        return float(value)

    if isinstance(value, dict):
        return {key: from_dynamodb(item) for key, item in value.items()}

    if isinstance(value, list):
        return [from_dynamodb(item) for item in value]

    return value


class MissionRepository:
    def __init__(self, table):
        self.table = table

    def create(self, mission: Mission) -> Mission:
        item = to_dynamodb(mission.model_dump(mode="json"))

        try:
            self.table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(mission_id)",
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise MissionConflictError("Mission already exists") from exc
            raise

        return mission

    def get(self, mission_id: UUID) -> Mission | None:
        response = self.table.get_item(
            Key={"mission_id": str(mission_id)},
            ConsistentRead=True,
        )

        item = response.get("Item")

        if item is None:
            return None

        return Mission.model_validate(from_dynamodb(item))

    def list_all(self) -> list[Mission]:
        items = []
        response = self.table.scan()

        items.extend(response.get("Items", []))

        while response.get("LastEvaluatedKey"):
            response = self.table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
            items.extend(response.get("Items", []))

        missions = [Mission.model_validate(from_dynamodb(item)) for item in items]

        return sorted(
            missions,
            key=lambda mission: mission.created_at,
            reverse=True,
        )

    def update(
        self,
        mission_id: UUID,
        changes: dict[str, Any],
    ) -> Mission:
        allowed_fields = {
            "name",
            "description",
            "priority",
            "parameters",
        }

        if not changes or not changes.keys() <= allowed_fields:
            raise ValueError("Invalid mission update fields")

        changes = {
            **changes,
            "updated_at": datetime.now(UTC).isoformat(),
        }

        names = {"#status": "status"}
        values = {":pending": "pending"}
        expressions = []

        for index, (field, value) in enumerate(changes.items()):
            name_key = f"#field{index}"
            value_key = f":value{index}"

            names[name_key] = field
            values[value_key] = to_dynamodb(value)

            expressions.append(f"{name_key} = {value_key}")

        try:
            response = self.table.update_item(
                Key={"mission_id": str(mission_id)},
                UpdateExpression="SET " + ", ".join(expressions),
                ConditionExpression=(
                    "attribute_exists(mission_id) AND #status = :pending"
                ),
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
                ReturnValues="ALL_NEW",
            )

        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise

            if self.get(mission_id) is None:
                raise MissionNotFoundError("Mission not found") from exc

            raise MissionConflictError("Only pending missions can be updated") from exc

        return Mission.model_validate(from_dynamodb(response["Attributes"]))

    def delete(self, mission_id: UUID) -> None:
        try:
            self.table.delete_item(
                Key={"mission_id": str(mission_id)},
                ConditionExpression=(
                    "attribute_exists(mission_id) AND #status = :pending"
                ),
                ExpressionAttributeNames={
                    "#status": "status",
                },
                ExpressionAttributeValues={
                    ":pending": "pending",
                },
            )

        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise

            if self.get(mission_id) is None:
                raise MissionNotFoundError("Mission not found") from exc

            raise MissionConflictError("Only pending missions can be deleted") from exc
