from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument as LaunchArg
from launch.substitutions import LaunchConfiguration as LaunchConfig
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        LaunchArg('pampas_params_path', default_value=['pampas_params_path'], description='Path for pampas yaml parameters file'),
        LaunchArg('namespace', default_value=['actuator_control'], description="Namespace for node"),
        LaunchArg('control_sub', default_value=['control'], description='Topic assingment to high level control msg'),
        LaunchArg('control_debug_pub', default_value=['/debug/steering_actuator/control'], description='Topic assingment to publish debug messages related to the actuator control'),
        Node(
            namespace=LaunchConfig('namespace'),
            package='control',
            executable='actuator_control_node.py',
            name='actuator_control_node',
            remappings=[
                ('control', LaunchConfig('control_sub')),
                ('/debug/steering_actuator/control', LaunchConfig('control_debug_pub'))
            ],
            arguments=[LaunchConfig('pampas_params_path')]
        )
])
