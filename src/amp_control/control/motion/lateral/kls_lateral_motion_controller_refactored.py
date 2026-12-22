"""Kinematics lateral speed, WEVJ 2022, 13, 100, equations (51), (52), (58).

Internal angles follow ROS (positive left). Output: negative left, positive right.
"""
import numpy as np


class KLS_Lateral_Motion_Controller:
    def __init__(self, vehicle_parameters, controller_gains, look_ahead_horizon=5,
                 min_speed=0.1, min_frenet_denominator=0.1):
        self.vehicle_parameters = vehicle_parameters
        self.controller_gains = controller_gains
        self.look_ahead_horizon = int(look_ahead_horizon)
        self.car_axle_length = float(vehicle_parameters.axle_length)
        self.steering_up_limit = float(vehicle_parameters.steering_up_limit)
        self.steering_down_limit = float(vehicle_parameters.steering_down_limit)
        self.min_speed = float(min_speed)
        self.min_frenet_denominator = float(min_frenet_denominator)
        values = [self.car_axle_length, self.steering_up_limit,
                  -self.steering_down_limit, self.min_speed,
                  self.min_frenet_denominator,
                  controller_gains.orientation_error_gain,
                  controller_gains.lateral_position_error_gain]
        if not np.all(np.isfinite(values)) or min(values) <= 0:
            raise ValueError('KLS dimensions, limits and gains must be finite and positive')
        if self.look_ahead_horizon < 3:
            raise ValueError('At least three fit points are required')
        self.ey = self.eh = self.curvature = self.steering_angle = 0.0

    @staticmethod
    def prepare_path(path):
        points = np.asarray(path, dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or not np.all(np.isfinite(points)):
            raise ValueError('Path must contain finite XY points')
        if len(points) < 2:
            raise ValueError('Path needs at least two distinct points')
        points = points[np.r_[True, np.linalg.norm(np.diff(points, axis=0), axis=1) > 1e-6]]
        if len(points) < 2:
            raise ValueError('Path needs at least two distinct points')
        return points

    def path_geometry(self, path, position):
        """Project onto segments and fit a local quadratic parameterized by arc length.

        The parametric form of (59) handles vertical paths as well as horizontal
        ones. Two distinct points represent a straight segment with zero curvature.
        """
        points = self.prepare_path(path)
        segments = np.diff(points, axis=0)
        lengths = np.linalg.norm(segments, axis=1)
        fractions = np.clip(np.sum((position - points[:-1]) * segments, axis=1)
                            / lengths**2, 0.0, 1.0)
        projected = points[:-1] + fractions[:, None] * segments
        index = int(np.argmin(np.linalg.norm(projected - position, axis=1)))
        reference = projected[index]
        tangent = segments[index] / lengths[index]
        curvature = 0.0
        if len(points) >= 3:
            count = min(self.look_ahead_horizon, len(points))
            start = max(0, min(index - count // 2, len(points) - count))
            arc = np.r_[0.0, np.cumsum(lengths)]
            s_ref = arc[index] + fractions[index] * lengths[index]
            local_s = arc[start:start + count] - s_ref
            scale = max(np.max(np.abs(local_s)), 1e-6)
            coefficients = np.polynomial.polynomial.polyfit(
                local_s / scale, points[start:start + count] - reference, 2)
            derivative = coefficients[1] / scale
            second = 2 * coefficients[2] / scale**2
            norm = np.linalg.norm(derivative)
            if norm < 1e-6 or np.dot(derivative, tangent) <= 0:
                raise ValueError('Degenerate local path tangent')
            tangent = derivative / norm
            curvature = (derivative[0]*second[1] - derivative[1]*second[0]) / norm**3
        self.reference_point = reference
        self.reference_index = index
        self.reference_path = points[index:]
        return reference, tangent, float(curvature)

    def update_steering_angle_control_signal(self, reference_trajectory, measured_state):
        state = np.array([measured_state.x_position, measured_state.y_position,
                          measured_state.yaw, measured_state.x_velocity,
                          measured_state.y_velocity], dtype=float)
        if not np.all(np.isfinite(state)):
            raise ValueError('Vehicle state must be finite')
        reference, tangent, curvature = self.path_geometry(reference_trajectory, state[:2])
        displacement = reference - state[:2]
        # (51): p_RP cross t_RP, positive when vehicle is left of path.
        ey = displacement[0]*tangent[1] - displacement[1]*tangent[0]
        # (52): tangent -> velocity, including sideslip if vy is provided.
        course = state[2] + np.arctan2(state[4], state[3])
        heading = course - np.arctan2(tangent[1], tangent[0])
        eh = np.arctan2(np.sin(heading), np.cos(heading))
        self.ey, self.eh, self.curvature = float(ey), float(np.degrees(eh)), curvature
        if state[3] < 0:
            raise ValueError('Reverse driving is not supported by this forward KLS')
        if state[3] < self.min_speed:
            self.steering_angle = 0.0  # (58) is undefined at rest.
            return 0.0
        denominator = 1 - curvature * ey
        if denominator <= self.min_frenet_denominator:
            raise ValueError('Vehicle is outside the regular Frenet domain')
        kh = self.controller_gains.orientation_error_gain
        ky = self.controller_gains.lateral_position_error_gain
        angle = np.arctan(self.car_axle_length * (
            -kh*np.sin(eh) - kh*ky*ey/state[3]
            + curvature*np.cos(eh)/denominator))
        self.steering_angle = float(np.clip(angle, self.steering_down_limit, self.steering_up_limit))
        limit = self.steering_up_limit if self.steering_angle >= 0 else -self.steering_down_limit
        return float(-self.steering_angle / limit)
