#!/usr/bin/env python3
"""Prepare test velocity, restamped path and isolated static TF for bag replay."""
from copy import deepcopy
import math

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
from geometry_msgs.msg import TwistStamped, TransformStamped
from nav_msgs.msg import Odometry, Path
from rcl_interfaces.msg import ParameterDescriptor
from tf2_msgs.msg import TFMessage


class KlsTestVelocity(Node):
    def __init__(self, **kwargs):
        super().__init__('kls_test_velocity', **kwargs)
        defaults = {
            'odom_topic': '/orbslam/odom',
            'velocity_topic': '/vehicle/velocity',
            'test_speed': 1.5,
            'reference_frame': 'base_link',
            'path_topic': '/path_concatenated',
            'path_output_topic': '/kls_test/path',
            'tf_static_topic': '/kls_test/tf_static',
            'publish_identity_tf': True,
            'control_frame': 'map',
            'odom_frame': 'orbslam3',
        }
        for name, value in defaults.items():
            self.declare_parameter(name, value, ParameterDescriptor(read_only=True))
        p = {name: self.get_parameter(name).value for name in defaults}
        if not math.isfinite(p['test_speed']) or p['test_speed'] < 0:
            raise ValueError('test_speed must be finite and nonnegative (m/s)')
        if any(not value for value in p.values() if isinstance(value, str)):
            raise ValueError('Topic and reference frame names must not be empty')
        inputs = {self.resolve_topic_name(p[name]) for name in ('odom_topic', 'path_topic')}
        outputs = {self.resolve_topic_name(p[name]) for name in (
            'velocity_topic', 'path_output_topic', 'tf_static_topic')}
        if inputs & outputs or len(outputs) != 3:
            raise ValueError('Output topics must be distinct from inputs and each other')
        self.settings = p
        self.path = None
        self.publisher = self.create_publisher(TwistStamped, p['velocity_topic'], 10)
        self.path_publisher = self.create_publisher(Path, p['path_output_topic'], 10)
        self.tf_publisher = self.create_publisher(
            TFMessage, p['tf_static_topic'],
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.identity_transform = None
        if p['publish_identity_tf']:
            parent, child = p['control_frame'].lstrip('/'), p['odom_frame'].lstrip('/')
            if not parent or not child or parent == child:
                raise ValueError('Identity TF requires two distinct nonempty frame names')
            self.identity_transform = TransformStamped()
            self.identity_transform.header.frame_id = parent
            self.identity_transform.child_frame_id = child
            self.identity_transform.transform.rotation.w = 1.0
            self.tf_publisher.publish(TFMessage(transforms=[self.identity_transform]))
        self.subscription = self.create_subscription(
            Odometry, p['odom_topic'], self.odom_callback, qos_profile_sensor_data)
        self.path_subscription = self.create_subscription(
            Path, p['path_topic'], self.path_callback, qos_profile_sensor_data)
        self.get_logger().info(
            f"TEST velocity: {p['test_speed']} m/s on {p['velocity_topic']}; "
            f"each timestamp comes from {p['odom_topic']}")
        self.get_logger().info(
            f"Test path: {p['path_topic']} -> {p['path_output_topic']}; "
            f"identity TF enabled={p['publish_identity_tf']} on {p['tf_static_topic']}. "
            'Identity assumes coincident map/SLAM origins; original bag topics are unchanged.')

    def path_callback(self, msg):
        self.path = deepcopy(msg) if len(msg.poses) >= 2 else None

    def odom_callback(self, msg):
        velocity = TwistStamped()
        velocity.header.stamp = deepcopy(msg.header.stamp)
        velocity.header.frame_id = self.settings['reference_frame']
        velocity.twist.linear.x = float(self.settings['test_speed'])
        self.publisher.publish(velocity)
        if self.path is not None:
            path = deepcopy(self.path)
            path.header.stamp = deepcopy(msg.header.stamp)
            for pose in path.poses:
                pose.header.stamp = deepcopy(msg.header.stamp)
            self.path_publisher.publish(path)


def main(args=None):
    rclpy.init(args=args)
    node = KlsTestVelocity()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
