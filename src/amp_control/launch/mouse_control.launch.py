from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    actuator_control = Node(
        package="amp_control",
        executable="actuator_control_node.py",
        name="actuator_control",
        output="screen",
        parameters=[
            {
                "update_rate_hz": 100,
                "board": "mock",
                "steering_actuator": "dc_motor",
                "steering_actuator_controller.kp": 100.0,
                "steering_actuator_controller.ki": 0.0,
                "steering_actuator_controller.kd": 0.0,
            }
        ],
    )

    mouse_position = Node(
        package="amp_control",
        executable="mouse_control_node.py",
        name="mouse_position",
        output="screen",
        parameters=[{"fullscreen": False}],
    )

    return LaunchDescription([actuator_control, mouse_position])
