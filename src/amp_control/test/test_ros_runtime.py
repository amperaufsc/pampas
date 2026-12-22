"""ROS 2 runtime tests using real message types and lifecycle transitions."""
from unittest.mock import patch
import numpy as np
import pytest
import rclpy
from geometry_msgs.msg import PoseStamped, TwistStamped
from nav_msgs.msg import Odometry, Path
from rclpy.lifecycle import TransitionCallbackReturn
from rclpy.parameter import Parameter
from ros2.kls_control_node_life import ControlNode
from ros2.kls_control_node import ControlNode as NormalControlNode


@pytest.fixture
def node():
    rclpy.init()
    node = ControlNode()
    assert node.trigger_configure() == TransitionCallbackReturn.SUCCESS
    assert node.trigger_activate() == TransitionCallbackReturn.SUCCESS
    yield node
    node.trigger_deactivate()
    node.trigger_cleanup()
    node.destroy_node()
    rclpy.shutdown()


def inputs(node, y=.2):
    stamp = node.get_clock().now().to_msg()
    path = Path()
    path.header.frame_id, path.header.stamp = 'map', stamp
    for x in [-2., 0., 2., 4.]:
        pose = PoseStamped()
        pose.pose.position.x = x
        path.poses.append(pose)
    odom = Odometry()
    odom.header = path.header
    odom.pose.pose.orientation.w = 1.
    odom.pose.pose.position.y = y
    odom.twist.twist.linear.x = 999.  # Must never enter the control calculation.
    velocity = TwistStamped()
    velocity.header.frame_id, velocity.header.stamp = 'base_link', stamp
    velocity.twist.linear.x = 2.
    return path, odom, velocity


def test_topic_callbacks_and_missing_velocity(node):
    path, odom, velocity = inputs(node)
    assert node.inputs[0].topic_name == '/path'
    assert node.inputs[1].topic_name == '/odom'
    assert node.inputs[2].topic_name == '/velocity'
    with patch.object(node.outputs['control'], 'publish') as publish:
        node.path_callback(path)
        node.odom_callback(odom)
        node.timer_callback()
        assert publish.call_args.args[0].brake == 1.
        node.velocity_callback(velocity)
        node.timer_callback()
        command = publish.call_args.args[0]
        assert command.steering > 0.  # Vehicle left of path -> steer right.
        assert command.brake < 1.
        assert node.control.ey == pytest.approx(.2)
        assert node.velocity[0] == 2.


def test_stale_invalid_and_wrong_frame_velocity(node):
    path, odom, velocity = inputs(node)
    node.path_callback(path)
    node.odom_callback(odom)
    for mode in ['stale', 'frame', 'nan', 'reverse']:
        velocity.header.frame_id = 'base_link'
        velocity.header.stamp = node.get_clock().now().to_msg()
        velocity.twist.linear.x = 2.
        if mode == 'stale':
            velocity.header.stamp.sec -= 2
        elif mode == 'frame':
            velocity.header.frame_id = 'camera'
        elif mode == 'nan':
            velocity.twist.linear.x = float('nan')
        else:
            velocity.twist.linear.x = -1.
        node.velocity_callback(velocity)
        with patch.object(node.outputs['control'], 'publish') as publish:
            node.timer_callback()
            command = publish.call_args.args[0]
            assert (command.steering, command.throttle, command.brake) == (0., 0., 1.)


def test_path_invalidation_and_stale_odometry(node):
    path, odom, velocity = inputs(node)
    node.path_callback(path)
    node.odom_callback(odom)
    node.velocity_callback(velocity)
    node.path_callback(Path())
    assert node.path is None
    node.path_callback(path)
    odom.header.stamp.sec -= 2
    node.odom_callback(odom)
    with patch.object(node.outputs['control'], 'publish') as publish:
        node.timer_callback()
        assert publish.call_args.args[0].brake == 1.


def test_tf_and_mounting_before_planar_projection(node):
    from geometry_msgs.msg import TransformStamped
    path, odom, velocity = inputs(node, y=0.)
    transform = TransformStamped()
    transform.header.frame_id = 'map'
    transform.child_frame_id = 'orbslam3'
    transform.transform.rotation.w = 1.
    transform.transform.translation.x = 10.
    node.tf_buffer.set_transform_static(transform, 'test')
    odom.header.frame_id = 'orbslam3'
    node.offset = np.array([1., 0., 0.])
    node.odom_callback(odom)
    np.testing.assert_allclose(node.vehicle_pose[0], [9., 0., 0.])


def test_lifecycle_reconfigure_does_not_leak_publishers(node):
    managed_count = len(node._managed_entities)
    assert node.trigger_deactivate() == TransitionCallbackReturn.SUCCESS
    assert node.control_timer is None
    assert node.trigger_cleanup() == TransitionCallbackReturn.SUCCESS
    assert len(node._managed_entities) == managed_count - 7
    assert node.trigger_configure() == TransitionCallbackReturn.SUCCESS
    assert len(node._managed_entities) == managed_count
    assert node.trigger_activate() == TransitionCallbackReturn.SUCCESS


def test_normal_node_uses_shared_runtime(node):
    normal = NormalControlNode()
    try:
        assert normal.control.__class__ is node.control.__class__
        assert normal.inputs[2].topic_name == '/velocity'
        assert normal.set_parameters([Parameter('wheelbase', value=0.)])[0].successful is False
    finally:
        normal.destroy_control()
        normal.destroy_node()


def test_atomic_tuning_validation_and_timer_replacement(node):
    previous_control = node.control
    result = node.set_parameters_atomically([
        Parameter('Key', value=2.0), Parameter('Keh', value=-1.0)])
    assert not result.successful
    assert node.control is previous_control
    assert node.settings['Key'] == 1.7
    previous_timer = node.control_timer
    result = node.set_parameters_atomically([
        Parameter('Key', value=2.0), Parameter('sampling_period', value=.02)])
    assert result.successful
    assert node.control.controller_gains.lateral_position_error_gain == 2.
    assert node.control_timer is not previous_timer
    assert node.longitudinal_controller.controller.T == .02
