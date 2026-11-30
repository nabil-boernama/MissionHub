import json
import time

import rclpy

from rclpy.action import ActionServer
from rclpy.node import Node
from std_msgs.msg import String

from missionhub_interfaces.action import ExecuteMission


class MissionExecutor(Node):
    def __init__(self):
        super().__init__("mission_executor")

        self.telemetry = self.create_publisher(
            String,
            "/missionhub/telemetry",
            10,
        )

        self.action_server = ActionServer(
            self,
            ExecuteMission,
            "execute_mission",
            self.execute_callback,
        )

        self.get_logger().info("Mission Executor ready")

    def execute_callback(self, goal_handle):
        request = goal_handle.request

        self.get_logger().info(
            f"Executing mission: {request.mission_id}"
        )

        result = ExecuteMission.Result()

        try:
            parameters = json.loads(request.parameters_json)

            duration = max(
                5,
                min(120, int(parameters.get("duration_seconds", 20))),
            )

            steps = 20

            for step in range(1, steps + 1):
                if not rclpy.ok():
                    raise RuntimeError("ROS shutdown")

                time.sleep(duration / steps)

                progress = step * 100 / steps

                if progress <= 20:
                    stage = "Preparing mission"
                elif progress <= 40:
                    stage = "Navigating to target"
                elif progress <= 80:
                    stage = f"Executing {request.mission_type}"
                elif progress < 100:
                    stage = "Returning to base"
                else:
                    stage = "Execution finished"

                feedback = ExecuteMission.Feedback()
                feedback.progress = float(progress)
                feedback.current_stage = stage

                goal_handle.publish_feedback(feedback)

                telemetry = {
                    "mission_id": request.mission_id,
                    "progress": progress,
                    "stage": stage,
                    "battery_level": round(100 - progress * 0.15, 1),
                    "simulated": True,
                }

                message = String()
                message.data = json.dumps(telemetry)

                self.telemetry.publish(message)

                self.get_logger().info(
                    f"[{progress:.0f}%] {stage}"
                )

            result.success = True
            result.message = "Mission executed successfully"

            result.result_json = json.dumps({
                "success": True,
                "mission_type": request.mission_type,
                "duration_seconds": duration,
                "simulated": True,
                "message": result.message,
            })

            goal_handle.succeed()

        except Exception as exc:
            self.get_logger().error(str(exc))

            result.success = False
            result.message = str(exc)

            result.result_json = json.dumps({
                "success": False,
                "reason": str(exc),
                "simulated": True,
            })

            goal_handle.abort()

        return result


def main(args=None):
    rclpy.init(args=args)

    node = MissionExecutor()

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
