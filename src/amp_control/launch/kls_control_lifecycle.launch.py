"""Refactored KLS controller lifecycle mappings; defaults target the rosbag test auxiliary."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import LifecycleNode
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    defaults = {
        'namespace': '',
        'pampas_params_path': os.path.join(get_package_share_directory('control'),
                                  'config', 'control_parameters.yaml'),
        'path': '/kls_test/path',
        'odom': '/orbslam/odom',
        'velocity': '/vehicle/velocity',
        'control': '/control_test',
        'steering_arrow': '/steering_arrow_test',
        'tf_static': '/kls_test/tf_static',
        'use_sim_time': 'true',
    }
    return LaunchDescription([
        *[DeclareLaunchArgument(name, default_value=value) for name, value in defaults.items()],
        LifecycleNode(
            package='control', executable='kls_control_node_life.py', name='control_node',
            namespace=LaunchConfiguration('namespace'), output='screen',
            parameters=[LaunchConfiguration('pampas_params_path'), {
                'use_sim_time': ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool),
                'velocity_topic': 'velocity',
            }],
            remappings=[
                ('path', LaunchConfiguration('path')),
                ('odom', LaunchConfiguration('odom')),
                ('velocity', LaunchConfiguration('velocity')),
                ('control', LaunchConfiguration('control')),
                ('steering_arrow', LaunchConfiguration('steering_arrow')),
                ('/tf_static', LaunchConfiguration('tf_static')),
            ]),
    ])
