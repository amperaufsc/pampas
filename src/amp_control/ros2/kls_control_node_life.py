#!/usr/bin/env python3
"""Lifecycle entry point for the refactored KLS controller."""
import rclpy
from rclpy.lifecycle import LifecycleNode, TransitionCallbackReturn
from control.motion.high_level_control.ros_controller import ControlRuntime


class ControlNode(ControlRuntime, LifecycleNode):
    def __init__(self):
        super().__init__('control_node')
        self.declare_control_parameters()
        self.configured = False

    def on_configure(self, state):
        try:
            self.configure_control(lifecycle=True)
        except ValueError as exc:
            self.get_logger().error(str(exc))
            return TransitionCallbackReturn.FAILURE
        self.configured = True
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state):
        result = super().on_activate(state)
        if result == TransitionCallbackReturn.SUCCESS:
            self.start_control()
        return result

    def on_deactivate(self, state):
        self.stop_control()
        self.publish_stop('Control deactivated')
        return super().on_deactivate(state)

    def on_cleanup(self, state):
        self.destroy_control()
        self.configured = False
        return super().on_cleanup(state)

    def on_shutdown(self, state):
        if self.configured:
            self.stop_control()
            self.publish_stop('Control shutting down')
            self.destroy_control()
            self.configured = False
        return super().on_shutdown(state)


def main(args=None):
    rclpy.init(args=args)
    node = ControlNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
