from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package="missionhub_agent",
            executable="executor",
            name="mission_executor",
            output="screen",
        ),
        Node(
            package="missionhub_agent",
            executable="agent",
            name="missionhub_agent",
            output="screen",
        ),
    ])
