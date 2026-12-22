"""Test the auxiliary publisher without changing the rest of the ROS graph."""
from unittest.mock import patch

import pytest
import rclpy
from nav_msgs.msg import Odometry, Path
from geometry_msgs.msg import PoseStamped
from tf2_ros import Buffer
from rclpy.time import Time
from rclpy.parameter import Parameter
from ros2.kls_test_velocity import KlsTestVelocity


def test_stamps_follow_odometry_including_bag_seek():
    rclpy.init()
    node = KlsTestVelocity(parameter_overrides=[Parameter('test_speed', value=2.3)])
    try:
        assert node.subscription.topic_name == '/orbslam/odom'
        assert node.publisher.topic_name == '/vehicle/velocity'
        assert {p.topic_name for p in node.publishers} - {
            '/rosout', '/parameter_events'} == {
                '/vehicle/velocity', '/kls_test/path', '/kls_test/tf_static'}
        with patch.object(node.publisher, 'publish') as publish:
            for sec, nanosec in [(100, 123456789), (101, 20), (50, 10)]:
                odom = Odometry()
                odom.header.stamp.sec, odom.header.stamp.nanosec = sec, nanosec
                odom.twist.twist.linear.x = 999.
                node.odom_callback(odom)
                result = publish.call_args.args[0]
                assert result.header.stamp == odom.header.stamp
                assert result.header.frame_id == 'base_link'
                assert result.twist.linear.x == pytest.approx(2.3)
                assert result.twist.linear.y == 0.
                assert result.twist.angular.z == 0.
                assert odom.twist.twist.linear.x == 999.
                odom.header.stamp.sec = 0
                assert result.header.stamp.sec == sec
            assert publish.call_count == 3
    finally:
        node.destroy_node()
        rclpy.shutdown()


def test_restamps_cached_path_and_invalidates_empty_path():
    rclpy.init()
    node = KlsTestVelocity()
    try:
        path = Path()
        path.header.frame_id = '/map'
        path.header.stamp.sec = 10
        for x in [1., 2.]:
            pose = PoseStamped()
            pose.header.stamp.sec = 12
            pose.pose.position.x = x
            path.poses.append(pose)
        node.path_callback(path)
        odom = Odometry()
        with patch.object(node.path_publisher, 'publish') as publish:
            for sec in [100, 101, 50]:
                odom.header.stamp.sec = sec
                odom.header.stamp.nanosec = 12345
                node.odom_callback(odom)
                result = publish.call_args.args[0]
                assert result.header.stamp == odom.header.stamp
                assert result.header.frame_id == '/map'
                assert all(p.header.stamp == odom.header.stamp for p in result.poses)
                assert [p.pose.position.x for p in result.poses] == [1., 2.]
            assert path.header.stamp.sec == 10
            assert path.poses[0].header.stamp.sec == 12
            node.path_callback(Path())
            node.odom_callback(odom)
            assert publish.call_count == 3
    finally:
        node.destroy_node()
        rclpy.shutdown()


def test_isolated_static_identity_is_valid_for_historical_times():
    rclpy.init()
    node = KlsTestVelocity()
    try:
        assert node.tf_publisher.topic_name == '/kls_test/tf_static'
        buffer = Buffer()
        buffer.set_transform_static(node.identity_transform, 'test')
        transform = buffer.lookup_transform('map', 'orbslam3', Time(seconds=1796838281))
        assert transform.transform.rotation.w == 1.
        assert transform.transform.rotation.x == 0.
        assert transform.transform.translation.x == 0.
    finally:
        node.destroy_node()
        rclpy.shutdown()
