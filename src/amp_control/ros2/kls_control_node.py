#!/usr/bin/env python3
"""Normal-node entry point sharing the same refactored KLS runtime as lifecycle."""
import rclpy
from rclpy.node import Node
from control.motion.high_level_control.ros_controller import ControlRuntime


class ControlNode(ControlRuntime, Node):
    def __init__(self):
        super().__init__('control_node')
        self.declare_control_parameters()
        self.configure_control()
        self.start_control()


def main(args=None):
    rclpy.init(args=args)
    node = ControlNode()
    try:
        rclpy.spin(node)
    finally:
        node.publish_stop('Control shutting down')
        node.destroy_control()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
