from datetime import UTC, datetime

from botocore.exceptions import ClientError

from app.modules.missions.repository import from_dynamodb
from app.modules.robots.schemas import Robot, RobotRegister


class RobotRepository:
    def __init__(self, table):
        self.table = table

    def register(self, data: RobotRegister) -> Robot:
        now = datetime.now(UTC).isoformat()

        response = self.table.update_item(
            Key={"robot_id": data.robot_id},
            UpdateExpression=(
                "SET #name = :name, "
                "robot_type = :type, "
                "capabilities = :capabilities, "
                "last_seen = :now, "
                "registered_at = if_not_exists(registered_at, :now), "
                "battery_level = if_not_exists(battery_level, :battery)"
            ),
            ExpressionAttributeNames={"#name": "name"},
            ExpressionAttributeValues={
                ":name": data.name,
                ":type": data.robot_type,
                ":capabilities": [capability.value for capability in data.capabilities],
                ":now": now,
                ":battery": 100,
            },
            ReturnValues="ALL_NEW",
        )

        return Robot.model_validate(from_dynamodb(response["Attributes"]))

    def get(self, robot_id: str) -> Robot | None:
        response = self.table.get_item(
            Key={"robot_id": robot_id},
            ConsistentRead=True,
        )

        item = response.get("Item")

        if item is None:
            return None

        return Robot.model_validate(from_dynamodb(item))

    def list_all(self) -> list[Robot]:
        response = self.table.scan()
        items = response.get("Items", [])

        while response.get("LastEvaluatedKey"):
            response = self.table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
            items.extend(response.get("Items", []))

        return [Robot.model_validate(from_dynamodb(item)) for item in items]

    def heartbeat(
        self,
        robot_id: str,
        battery_level: int,
    ) -> Robot | None:
        try:
            response = self.table.update_item(
                Key={"robot_id": robot_id},
                UpdateExpression=("SET last_seen = :now, battery_level = :battery"),
                ConditionExpression="attribute_exists(robot_id)",
                ExpressionAttributeValues={
                    ":now": datetime.now(UTC).isoformat(),
                    ":battery": battery_level,
                },
                ReturnValues="ALL_NEW",
            )

        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None

            raise

        return Robot.model_validate(from_dynamodb(response["Attributes"]))
