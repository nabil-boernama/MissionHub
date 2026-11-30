import json
import os
import time

import rclpy

from rclpy.action import ActionClient
from rclpy.node import Node

from missionhub_interfaces.action import ExecuteMission

from missionhub_agent.cloud_client import APIError, MissionHubClient


class MissionHubAgent(Node):
    def __init__(self):
        super().__init__("missionhub_agent")

        self.robot_id = os.getenv(
            "MISSIONHUB_ROBOT_ID",
            "robot-001",
        )

        self.robot_name = os.getenv(
            "MISSIONHUB_ROBOT_NAME",
            "Vayuastra-01",
        )

        self.api = MissionHubClient()

        self.action_client = ActionClient(
            self,
            ExecuteMission,
            "execute_mission",
        )

        self.registered = False
        self.active_mission_id = None
        self.battery_level = 100
        self.last_heartbeat = 0.0

        self.pending_feedback = None
        self.pending_result = None

        self.timer = self.create_timer(2.0, self.tick)

        self.get_logger().info(
            f"MissionHub Agent started: {self.robot_id}"
        )

        self.get_logger().info(
            f"API: {self.api.base_url}"
        )

    def register(self):
        self.api.post(
            "/robots",
            {
                "robot_id": self.robot_id,
                "name": self.robot_name,
                "robot_type": "drone",
                "capabilities": [
                    "inspection",
                    "survey",
                    "delivery",
                    "patrol",
                    "custom",
                ],
            },
        )

        self.registered = True

        self.get_logger().info(
            "Robot registered successfully"
        )

    def heartbeat(self):
        self.api.post(
            f"/robots/{self.robot_id}/heartbeat",
            {"battery_level": self.battery_level},
        )

        self.last_heartbeat = time.monotonic()

    def tick(self):
        try:
            if not self.registered:
                self.register()

            if time.monotonic() - self.last_heartbeat >= 5:
                self.heartbeat()

            if self.pending_result is not None:
                self.report_result()
                return

            if self.pending_feedback is not None:
                self.report_progress()

            if self.active_mission_id is not None:
                return

            if not self.action_client.server_is_ready():
                return

            mission = self.api.get(
                f"/robots/{self.robot_id}/mission"
            )

            if mission is None:
                return

            if mission["status"] == "running":
                self.get_logger().warning(
                    "Existing running mission requires recovery"
                )
                return

            if mission["status"] == "assigned":
                self.start_mission(mission)

        except APIError as exc:
            if exc.status_code == 404:
                self.registered = False

            self.get_logger().error(str(exc))

        except Exception as exc:
            self.get_logger().error(str(exc))

    def start_mission(self, mission):
        mission_id = mission["mission_id"]

        self.api.post(
            f"/missions/{mission_id}/start",
            {"robot_id": self.robot_id},
        )

        self.active_mission_id = mission_id

        goal = ExecuteMission.Goal()

        goal.mission_id = mission_id
        goal.mission_type = mission["mission_type"]

        goal.parameters_json = json.dumps(
            mission["parameters"]
        )

        self.get_logger().info(
            f"Received mission: {mission['name']}"
        )

        try:
            future = self.action_client.send_goal_async(
                goal,
                feedback_callback=self.feedback_callback,
            )

            future.add_done_callback(
                self.goal_response_callback
            )

        except Exception as exc:
            self.pending_result = (
                False,
                {"reason": str(exc)},
            )

    def goal_response_callback(self, future):
        try:
            goal_handle = future.result()

            if not goal_handle.accepted:
                self.pending_result = (
                    False,
                    {"reason": "ROS action goal rejected"},
                )
                return

            self.get_logger().info(
                "Mission accepted by ROS executor"
            )

            result_future = goal_handle.get_result_async()

            result_future.add_done_callback(
                self.result_callback
            )

        except Exception as exc:
            self.pending_result = (
                False,
                {"reason": str(exc)},
            )

    def feedback_callback(self, feedback_message):
        if self.active_mission_id is None:
            return

        feedback = feedback_message.feedback

        progress = int(feedback.progress)

        self.battery_level = max(
            0,
            int(100 - progress * 0.15),
        )

        self.pending_feedback = {
            "robot_id": self.robot_id,
            "progress": progress,
            "current_stage": feedback.current_stage,
        }

        self.get_logger().info(
            f"Progress: {progress}% - "
            f"{feedback.current_stage}"
        )

    def report_progress(self):
        self.api.post(
            f"/missions/{self.active_mission_id}/progress",
            self.pending_feedback,
        )

        self.pending_feedback = None

    def result_callback(self, future):
        try:
            result = future.result().result

            self.pending_result = (
                result.success,
                json.loads(result.result_json),
            )

        except Exception as exc:
            self.pending_result = (
                False,
                {"reason": str(exc)},
            )

    def report_result(self):
        success, result = self.pending_result

        operation = "complete" if success else "fail"

        try:
            self.api.post(
                f"/missions/{self.active_mission_id}/{operation}",
                {
                    "robot_id": self.robot_id,
                    "result": result,
                },
            )

        except APIError as exc:
            if exc.status_code != 409:
                raise

            mission = self.api.get(
                f"/missions/{self.active_mission_id}"
            )

            expected = "completed" if success else "failed"

            if mission["status"] != expected:
                raise

        self.get_logger().info(
            f"Mission finished: {operation.upper()}"
        )

        self.active_mission_id = None
        self.pending_feedback = None
        self.pending_result = None


def main(args=None):
    rclpy.init(args=args)

    node = MissionHubAgent()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
