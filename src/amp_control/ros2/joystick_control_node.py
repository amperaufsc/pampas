#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
import evdev
from evdev import ecodes

from fs_msgs.msg import ControlCommand


def map_range(x, in_min, in_max, out_min, out_max):
    return (x - in_min) * (out_max - out_min) / (in_max - in_min) + out_min


class JoystickPositionNode(Node):
    def __init__(self):
        super().__init__("joystick_position")

        self._x = 0.0
        self._y = 0.0

        try:
            self._devices = [evdev.InputDevice(p) for p in evdev.list_devices()]
            self._joystick = next(
                d for d in self._devices if ecodes.EV_ABS in d.capabilities()
            )
            print("Using:", self._joystick.path, self._joystick.name)
        except StopIteration:
            self.get_logger().fatal("No joystick found")
            raise SystemExit(1)
        except OSError as e:
            self.get_logger().fatal(f"Joystick error: {e}")
            raise SystemExit(1)

        self._x_info = self._joystick.absinfo(ecodes.ABS_X)
        self._y_info = self._joystick.absinfo(ecodes.ABS_Y)

        self._pub = self.create_publisher(ControlCommand, "/control", 10)
        self.create_timer(1.0 / 50, self.tick)

    def tick(self):
        try:
            while (event := self._joystick.read_one()) is not None:
                if event.type != ecodes.EV_ABS:
                    continue
                if event.code == ecodes.ABS_X:
                    self._x = map_range(
                        event.value, self._x_info.min, self._x_info.max, -1.0, 1.0
                    )
                elif event.code == ecodes.ABS_Y:
                    self._y = map_range(
                        event.value, self._y_info.min, self._y_info.max, -1.0, 1.0
                    )
        except OSError as e:
            self.get_logger().fatal(f"Joystick disconnected: {e}")
            raise SystemExit(1)

        msg = ControlCommand()
        msg.throttle = self._y
        msg.steering = self._x
        msg.brake = 0.0
        self._pub.publish(msg)


def main(args=None):
    rclpy.init()
    node = JoystickPositionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
