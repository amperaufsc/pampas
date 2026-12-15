from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import DeclareLaunchArgument as LaunchArg
from launch.substitutions import LaunchConfiguration as LaunchConfig

from launch_ros.actions import LifecycleNode


def generate_launch_description():
    return LaunchDescription([

        LaunchArg('pampas_params_path', default_value='pampas_params_path', description='Path of Pampas yaml parameters file'), 
        LaunchArg('namespace', default_value=''),
        LaunchArg('path', default_value='path'),
        LaunchArg('path_concatenated', default_value='path_concatenated'),
        LaunchArg('track_pointcloud', default_value='track_pointcloud'),
        LaunchArg('odom', default_value='/orbslam/odom'),
        LaunchArg('track', default_value='/mapper/track'),
        LaunchArg('go', default_value='/as_amp/mission_selected/go'),

        LifecycleNode(
            package='path_planning',
            executable='path_node_life.py',
            name='path_node',
            namespace=LaunchConfig('namespace'),
            output='screen',

            remappings=[
                ('path', LaunchConfig('path')),
                ('path_concatenated', LaunchConfig('path_concatenated')),
                ('odom', LaunchConfig('odom')),
                ('go', LaunchConfig('go')),
                ('track', LaunchConfig('track')),
                ('track_pointcloud', LaunchConfig('track_pointcloud'))
            ],

            parameters=[LaunchConfig('pampas_params_path')]
        )
    ])