import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, LogInfo 
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory
from launch.actions import TimerAction
from launch.actions import DeclareLaunchArgument as LaunchArg
from amp_utils.definitions import get_file_path_from_root


def generate_launch_description():
    #
    # Pampas file config path declaration
    #
    pampas_config_default_path = get_file_path_from_root("/config/pampas_params.yaml")

    #
    #   Perception
    #
    perception_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('perception'), 'launch', 'amp_perception_lifecycle.launch.py')
        ),
        launch_arguments={"pampas_params_path" : LaunchConfiguration("pampas_params_path"),
                          'namespace':""}.items()
    )

    camera_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('depthai_ros_driver'), 'launch', 'camera.launch.py')
        )
    )

    yolo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('yolobot_recognition'), 'launch', 'yolov8_lifecycle.launch.py')
        ),
        launch_arguments={"pampas_params_path" : LaunchConfiguration("pampas_params_path"),
                          'namespace':""}.items()
    )

    #
    #   Mapper
    #
    mapper_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('mapper'), 'launch', 'mapper_lifecycle.launch.py')
        ),
        launch_arguments={"pampas_params_path" : LaunchConfiguration("pampas_params_path"),
                          'odom':'/orbslam/odom',
                          'track':'/track',
                          'track_pub':'/mapper/track'}.items()
    )

    odometry_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('mapper'), 'launch', 'odometry.launch.py')
        ),
        launch_arguments={'pose_sub':'/AMP/orbslam/pose',
                          'odom_pub':'/orbslam/odom'
                         }.items()
    )

    orbslam3_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('orbslam3_ros2'), 'launch', 'amp_stereo.launch.py')),
            launch_arguments={'left_camera':"/oak/left/image_raw",
                          'right_camera':"/oak/right/image_raw",
                          'frame_id':'orbslam3',
                          'namespace':"/AMP"}.items()
    )

    #
    #   Motion
    #
    path_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('path_planning'), 'launch', 'path_planning_lifecycle.launch.py')
        ),
        launch_arguments={"pampas_params_path" : LaunchConfiguration("pampas_params_path")}.items()
    )

    control_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('control'), 'launch', 'kls_control_lifecycle.launch.py')
        ),
        launch_arguments={
            'pampas_params_path': LaunchConfiguration('pampas_params_path'),
            'path': '/kls_test/path',
            'odom': '/orbslam/odom',
            'velocity': '/vehicle/velocity',
            'control': '/control',
            'steering_arrow': '/steering_arrow',
            'tf_static': '/kls_test/tf_static',
            'use_sim_time': 'false',
        }.items()
    )

    kls_test_velocity_node = Node(
        package='control',
        executable='kls_test_velocity.py',
        name='kls_test_velocity',
        namespace='',
        output='screen',
        parameters=[{
            'test_speed': ParameterValue(LaunchConfiguration('test_speed'), value_type=float),
        }],
    )

    actuator_control_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('control'), 'launch', 'actuator_control.launch.py')
        ),
        launch_arguments={"pampas_params_path" : LaunchConfiguration("pampas_params_path")}.items()
    )

    check_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('control'), 'launch', 'check_lifecycle.launch.py')
        )
    )

    #
    # State Machine
    #
    state_machine_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('amp_sm'), 'launch', 'state_machine.launch.py')
        )
    )

    repeater_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('amp_sm'), 'launch', 'repeater_lifecycle.launch.py')
        ),
        launch_arguments={
                    # Subscribe topics
                    'mission_select_in' : "/as_amp/mission_select",
                    'go_in' : "/as_amp/res/go",
                    'ready_in' : "/as_amp/res/as_ready",
                    'emergency_in' : "/as_amp/res/as_emergency",
                    #Publish topics
                    'mission_go_out' : "/as_amp/mission_selected/go",
                    'go_out' : "/as_amp/res/go_out", 
                    'ready_out' : "/as_amp/res/as_ready_out",
                    'emergency_out' : "/as_amp/res/as_emergency_out",
                    'namespace':""
                    }.items()
    )
    delayed_smacc_launch = TimerAction(
            period=10.0,
            actions=[LogInfo(msg="Initializing PAMPAS"),
                     state_machine_launch]
        )
    

    #
    # Software/Hardware integration
    #
    can_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('amp_utils'), 'launch', 'can_pub.launch.py')
        ),
        launch_arguments={'autonomous_mode_topic' : "/as_amp/mission_select",
                    'as_status_topic' : "/as_amp/res/as_ready",
                    'go_signal_topic' : "/as_amp/res/go",
                    'emergency_topic' : "/as_amp/res/as_emergency",
                    'namespace':""
                    }.items()
    )

    vectornav_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('vectornav'), 'launch', 'vectornav.launch.py')
        )
    )

    return LaunchDescription([
        LaunchArg('pampas_params_path',
                  default_value=pampas_config_default_path,
                  description='Path of Pampas yaml parameters file'),
        LaunchArg('test_speed',
                  default_value='1.5',
                  description='Test longitudinal velocity in m/s for the refactored KLS controller'),
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='left_camera_optical_tf',
            arguments=[
                '--x', '0', '--y', '0', '--z', '0',
                '--qx', '-0.5', '--qy', '0.5', '--qz', '-0.5', '--qw', '0.5',
                '--frame-id', 'left_camera_link',
                '--child-frame-id', 'oak_left_camera_optical_frame'
            ]
        ),
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='map_orbslam_tf',
            arguments=[
                '--x', '0', '--y', '0', '--z', '0',
                '--qx', '0', '--qy', '0', '--qz', '0', '--qw', '1',
                '--frame-id', 'map',
                '--child-frame-id', 'orbslam3'
            ]
        ),
        camera_launch,
        yolo_launch,
        perception_launch,
        path_launch,
        mapper_launch,
        kls_test_velocity_node,
        control_launch,
        actuator_control_launch,
        repeater_launch,
        odometry_launch,
        check_launch,
        vectornav_launch,
        delayed_smacc_launch,
        orbslam3_launch
        ])
