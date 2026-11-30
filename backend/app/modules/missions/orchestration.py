from datetime import UTC, datetime
from uuid import UUID

from botocore.exceptions import ClientError

from app.modules.missions.exceptions import (
    MissionConflictError,
    MissionNotFoundError,
)
from app.modules.missions.models import Mission
from app.modules.missions.repository import (
    MissionRepository,
    from_dynamodb,
    to_dynamodb,
)


class MissionOrchestrator:
    def __init__(self, table):
        self.table = table

    def transition(
        self,
        mission_id: UUID,
        expected_status: str,
        changes: dict,
        robot_id: str | None = None,
        minimum_progress: int | None = None,
    ) -> Mission:
        changes = {
            **changes,
            "updated_at": datetime.now(UTC).isoformat(),
        }

        names = {"#status": "status"}
        values = {":expected": expected_status}

        condition = "attribute_exists(mission_id) AND #status = :expected"

        if robot_id is not None:
            names["#robot"] = "assigned_robot_id"
            values[":robot"] = robot_id
            condition += " AND #robot = :robot"

        if minimum_progress is not None:
            names["#progress"] = "progress"
            values[":progress"] = minimum_progress

            condition += (
                " AND (attribute_not_exists(#progress) OR #progress <= :progress)"
            )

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
                ConditionExpression=condition,
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
                ReturnValues="ALL_NEW",
            )

        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise

            mission = MissionRepository(self.table).get(mission_id)

            if mission is None:
                raise MissionNotFoundError("Mission not found") from exc

            raise MissionConflictError(
                "Invalid mission state, robot assignment, or progress"
            ) from exc

        return Mission.model_validate(from_dynamodb(response["Attributes"]))
