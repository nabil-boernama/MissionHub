from glob import glob

from setuptools import find_packages, setup


package_name = "missionhub_agent"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/" + package_name],
        ),
        (
            "share/" + package_name,
            ["package.xml"],
        ),
        (
            "share/" + package_name + "/launch",
            glob("launch/*.launch.py"),
        ),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="MissionHub",
    maintainer_email="maintainer@example.com",
    description="MissionHub cloud robotics agent",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "agent = missionhub_agent.agent_node:main",
            "executor = missionhub_agent.executor_node:main",
        ],
    },
)
