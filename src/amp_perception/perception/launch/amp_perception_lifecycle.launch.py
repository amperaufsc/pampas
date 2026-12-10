from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument as LaunchArg
from ament_index_python.packages import get_package_share_directory
from launch.substitutions import LaunchConfiguration
import os
   
def generate_launch_description():
    return LaunchDescription([
        LaunchArg('pampas_params_path', default_value=['pampas_params_path'], description='Path for pampas yaml parameters file'),
        LaunchArg('namespace',default_value=[''],description='namespace for Node'),
        LaunchArg('disparity',default_value=['/oak/stereo/image_raw'],description='disparity img topic'),
        LaunchArg('inference',default_value=['inference'],description='yolo inference topic'),
        LaunchArg('camera/left',default_value=['/oak/left/image_raw'],description='camera left topic'),
        LaunchArg('camera/right',default_value=['/oak/right/image_raw'],description='camera right topic'),
        LaunchArg('track',default_value=['track'],description='track msg topic'),

        Node(
            package='perception',
            executable='perception_lifecycle_node.py',
            name='perception_node',
            namespace=LaunchConfiguration('namespace'),
            output='screen',
            remappings=[
                ('disparity', LaunchConfiguration('disparity')),
                ('inference', LaunchConfiguration('inference')),
                ('camera/left', LaunchConfiguration('camera/left')),
                ('camera/right', LaunchConfiguration('camera/right')), 
                ('track', LaunchConfiguration('track'))
            ],
            parameters=[LaunchConfiguration('pampas_params_path')]
        )
        ])

