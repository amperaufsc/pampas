"""Shared runtime for normal and lifecycle ROS 2 nodes.

Pose, path and velocity are independent ROS inputs. Odometry.twist is deliberately
ignored: the mapper adapter currently fills it with a constant speed.
"""
import numpy as np
from geometry_msgs.msg import PoseStamped, Point, TwistStamped
from nav_msgs.msg import Odometry, Path
from std_msgs.msg import Float32
from visualization_msgs.msg import Marker
from fs_msgs.msg import ControlCommand
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
from rclpy.time import Time
from rclpy.qos import qos_profile_sensor_data
from tf2_ros import Buffer, TransformException, TransformListener

from control.motion.high_level_control.geometry import quaternion_matrix, reference_pose, rpy_matrix
from control.motion.lateral.kls_lateral_motion_controller_gains import KLS_Lateral_Motion_Controller_Gains
from control.motion.lateral.kls_lateral_motion_controller_refactored import KLS_Lateral_Motion_Controller
from control.motion.lateral.vehicle_parameters import Vehicle_Parameters
from control.motion.lateral.vehicle_state import Vehicle_State
from control.motion.longitudinal.longitudinal_controller import Longitudinal_Controller


DEFAULTS = {
    'Kp': 0.05, 'Ki': 0.01, 'Kd': 0.0, 'Key': 1.7, 'Keh': 1.5,
    'speed': 1.0, 'sampling_period': 0.01,
    'wheelbase': 1.0, 'steering_left_limit_deg': 35.0,
    'steering_right_limit_deg': 35.0, 'fit_points': 5,
    'min_speed': 0.1, 'min_frenet_denominator': 0.1,
    'control_frame': 'map', 'reference_frame': 'base_link',
    'camera_x': 0.0, 'camera_y': 0.0, 'camera_z': 0.0,
    'camera_roll': 0.0, 'camera_pitch': 0.0, 'camera_yaw': 0.0,
    'velocity_topic': 'velocity',
    'odom_timeout': 0.5, 'velocity_timeout': 0.5, 'path_timeout': 1.0,
}


TUNABLE = {'Kp', 'Ki', 'Kd', 'Key', 'Keh', 'speed', 'sampling_period'}

def frame_name(value):
    return value.lstrip('/')


def xyz(value):
    return np.array([value.x, value.y, value.z], dtype=float)


def rotation(value):
    return quaternion_matrix([value.x, value.y, value.z, value.w])


class ControlRuntime:
    def declare_control_parameters(self):
        for name, default in DEFAULTS.items():
            self.declare_parameter(name, default,
                                   ParameterDescriptor(read_only=name not in TUNABLE))
        self.add_on_set_parameters_callback(self.params_callback)

    def params_callback(self, parameters):
        updates = {param.name: param.value for param in parameters if param.name in TUNABLE}
        if not updates:
            return SetParametersResult(successful=True)
        try:
            for name, value in updates.items():
                if not isinstance(value, (int, float)) or not np.isfinite(value):
                    raise ValueError(f'{name} must be finite and numeric')
                if value < 0 or (name in {'Key', 'Keh', 'sampling_period'} and value == 0):
                    raise ValueError(f'Invalid value for {name}')
            if hasattr(self, 'settings'):
                p = dict(self.settings, **updates)
                gains = KLS_Lateral_Motion_Controller_Gains(p['Key'], p['Keh'])
                control = KLS_Lateral_Motion_Controller(
                    self.control.vehicle_parameters, gains, p['fit_points'],
                    p['min_speed'], p['min_frenet_denominator'])
                longitudinal = Longitudinal_Controller(
                    p['Kp'], p['Ki'], p['Kd'], p['sampling_period'], p['speed'])
                # Validation finishes before any state or timer is changed.
                if 'sampling_period' in updates and self.control_timer is not None:
                    timer = self.create_timer(p['sampling_period'], self.timer_callback)
                    self.destroy_timer(self.control_timer)
                    self.control_timer = timer
                self.settings = p
                if {'Key', 'Keh'} & updates.keys():
                    self.control = control
                if {'Kp', 'Ki', 'Kd', 'speed', 'sampling_period'} & updates.keys():
                    self.longitudinal_controller = longitudinal
            return SetParametersResult(successful=True)
        except ValueError as exc:
            return SetParametersResult(successful=False, reason=str(exc))

    def configure_control(self, lifecycle=False):
        self.lifecycle_publishers = lifecycle
        self.settings = {name: self.get_parameter(name).value for name in DEFAULTS}
        p = self.settings
        numeric = [value for value in p.values() if isinstance(value, (int, float))]
        if not np.all(np.isfinite(numeric)):
            raise ValueError('Control parameters must be finite')
        for name in ('sampling_period', 'wheelbase', 'steering_left_limit_deg',
                     'steering_right_limit_deg', 'min_speed', 'min_frenet_denominator',
                     'Key', 'Keh', 'odom_timeout', 'velocity_timeout', 'path_timeout'):
            if p[name] <= 0:
                raise ValueError(f'{name} must be positive')
        if min(p[name] for name in ('Kp', 'Ki', 'Kd', 'speed')) < 0:
            raise ValueError('PID gains and target speed must be nonnegative')
        if not all(p[name] for name in ('control_frame', 'reference_frame', 'velocity_topic')):
            raise ValueError('Frames and velocity topic must be nonempty')
        if max(p['steering_left_limit_deg'], p['steering_right_limit_deg']) >= 90:
            raise ValueError('Steering limits must be below 90 degrees')
        vehicle = Vehicle_Parameters(p['wheelbase'], np.radians(p['steering_left_limit_deg']),
                                     -np.radians(p['steering_right_limit_deg']))
        gains = KLS_Lateral_Motion_Controller_Gains(p['Key'], p['Keh'])
        self.control = KLS_Lateral_Motion_Controller(
            vehicle, gains, p['fit_points'], p['min_speed'], p['min_frenet_denominator'])
        self.reset_longitudinal()
        self.path = self.vehicle_pose = self.velocity = None
        self.odom_stamp = self.velocity_stamp = self.path_stamp = None
        self.offset = np.array([p['camera_x'], p['camera_y'], p['camera_z']])
        self.mounting = rpy_matrix(p['camera_roll'], p['camera_pitch'], p['camera_yaw'])
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        publish = self.create_lifecycle_publisher if lifecycle else self.create_publisher
        self.outputs = {
            'control': publish(ControlCommand, 'control', 10),
            'speed': publish(Float32, '/speed', 10),
            'eh': publish(Float32, '/eh', 10),
            'ey': publish(Float32, '/ey', 10),
            'erro_ant': publish(Float32, '/erro_ant', 10),
            'path': publish(Path, 'reference_path', 10),
            'arrow': publish(Marker, 'steering_arrow', 10),
        }
        self.inputs = [
            self.create_subscription(Path, 'path', self.path_callback, 10),
            self.create_subscription(Odometry, 'odom', self.odom_callback, qos_profile_sensor_data),
            self.create_subscription(TwistStamped, p['velocity_topic'], self.velocity_callback,
                                     qos_profile_sensor_data),
        ]
        self.control_timer = None
        self.get_logger().info(
            f"KLS eq. (58): velocity from {p['velocity_topic']} (TwistStamped, m/s); "
            'waiting for fresh path, pose and velocity')

    def reset_longitudinal(self):
        p = self.settings
        self.longitudinal_controller = Longitudinal_Controller(
            p['Kp'], p['Ki'], p['Kd'], p['sampling_period'], p['speed'])

    def start_control(self):
        self.control_timer = self.create_timer(self.settings['sampling_period'], self.timer_callback)

    def stop_control(self):
        if self.control_timer is not None:
            self.destroy_timer(self.control_timer)
            self.control_timer = None

    def destroy_control(self):
        self.stop_control()
        for subscription in self.inputs:
            self.destroy_subscription(subscription)
        for publisher in self.outputs.values():
            destroy = self.destroy_lifecycle_publisher if self.lifecycle_publishers else self.destroy_publisher
            destroy(publisher)
        self.tf_listener.unregister()
        self.inputs = []
        self.outputs = {}

    def transform(self, header):
        source = frame_name(header.frame_id)
        target = frame_name(self.settings['control_frame'])
        if not source:
            raise ValueError('Input frame_id is required')
        if source == target:
            return np.zeros(3), np.eye(3)
        transform = self.tf_buffer.lookup_transform(target, source, Time.from_msg(header.stamp)).transform
        return xyz(transform.translation), rotation(transform.rotation)

    def warn(self, reason):
        self.get_logger().warning(str(reason), throttle_duration_sec=2.0)

    def path_callback(self, msg):
        self.path = None
        try:
            translation, basis = self.transform(msg.header)
            points = np.array([xyz(item.pose.position) for item in msg.poses])
            if points.shape != (len(msg.poses), 3):
                raise ValueError('Empty path')
            self.path = self.control.prepare_path((points @ basis.T + translation)[:, :2])
            self.path_stamp = Time.from_msg(msg.header.stamp)
        except (ValueError, TransformException) as exc:
            self.warn(f'Invalid path: {exc}')

    def odom_callback(self, msg):
        self.vehicle_pose = None
        try:
            translation, basis = self.transform(msg.header)
            pose = msg.pose.pose
            # Full 3D mounting transform, projected to planar KLS only afterwards.
            position, orientation = reference_pose(
                translation + basis @ xyz(pose.position), basis @ rotation(pose.orientation),
                self.offset, self.mounting)
            self.vehicle_pose = (position, float(np.arctan2(orientation[1, 0], orientation[0, 0])))
            self.odom_stamp = Time.from_msg(msg.header.stamp)
        except (ValueError, TransformException) as exc:
            self.warn(f'Invalid odometry: {exc}')

    def velocity_callback(self, msg):
        self.velocity = None
        value = xyz(msg.twist.linear)
        if frame_name(msg.header.frame_id) != frame_name(self.settings['reference_frame']):
            self.warn('Velocity must be expressed at the reference point in reference_frame')
        elif not np.all(np.isfinite(value)) or value[0] < 0:
            self.warn('Velocity must be finite and forward; reverse is unsupported')
        else:
            self.velocity = value
            self.velocity_stamp = Time.from_msg(msg.header.stamp)

    def fresh(self, timestamp, timeout):
        if timestamp is None:
            return False
        age = (self.get_clock().now() - timestamp).nanoseconds * 1e-9
        return 0 <= age <= timeout

    def publish_stop(self, reason):
        self.warn(reason)
        self.reset_longitudinal()
        msg = ControlCommand()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = frame_name(self.settings['reference_frame'])
        msg.steering, msg.throttle, msg.brake = 0.0, 0.0, 1.0
        self.outputs['control'].publish(msg)

    def timer_callback(self):
        p = self.settings
        if (self.path is None or self.vehicle_pose is None or self.velocity is None
                or not self.fresh(self.path_stamp, p['path_timeout'])
                or not self.fresh(self.odom_stamp, p['odom_timeout'])
                or not self.fresh(self.velocity_stamp, p['velocity_timeout'])):
            self.publish_stop('KLS waiting: missing, invalid or stale path/pose/velocity')
            return
        position, yaw = self.vehicle_pose
        state = Vehicle_State(position[0], position[1], yaw,
                              self.velocity[0], self.velocity[1], 0.0)
        try:
            steering = self.control.update_steering_angle_control_signal(self.path, state)
        except (ValueError, np.linalg.LinAlgError) as exc:
            self.publish_stop(f'KLS cannot compute command: {exc}')
            return
        throttle, brake = self.longitudinal_controller.update_torque_control_signal(self.path, state)
        if not np.all(np.isfinite([steering, throttle, brake])):
            self.publish_stop('Control produced a nonfinite command')
            return
        msg = ControlCommand()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = frame_name(self.settings['reference_frame'])
        msg.steering, msg.throttle, msg.brake = steering, float(throttle), float(brake)
        self.outputs['control'].publish(msg)
        for name, value in [('speed', self.velocity[0]), ('eh', self.control.eh),
                            ('ey', self.control.ey), ('erro_ant', self.longitudinal_controller.erro)]:
            self.outputs[name].publish(Float32(data=float(value)))
        self.publish_geometry(position, yaw)

    def publish_geometry(self, position, yaw):
        header_frame = frame_name(self.settings['control_frame'])
        stamp = self.get_clock().now().to_msg()
        path = Path()
        path.header.frame_id, path.header.stamp = header_frame, stamp
        for point in self.control.reference_path:
            pose = PoseStamped()
            pose.header = path.header
            pose.pose.position.x, pose.pose.position.y = map(float, point)
            pose.pose.orientation.w = 1.0
            path.poses.append(pose)
        self.outputs['path'].publish(path)
        marker = Marker()
        marker.header = path.header
        marker.ns, marker.id = 'kls', 0
        marker.type, marker.action = Marker.ARROW, Marker.ADD
        heading = yaw + self.control.steering_angle
        marker.points = [Point(x=float(position[0]), y=float(position[1]), z=float(position[2])),
                         Point(x=float(position[0]+np.cos(heading)),
                               y=float(position[1]+np.sin(heading)), z=float(position[2]))]
        marker.scale.x, marker.scale.y, marker.scale.z = 0.05, 0.10, 0.15
        marker.color.b, marker.color.a = 1.0, 1.0
        self.outputs['arrow'].publish(marker)
