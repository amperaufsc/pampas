"""Numerical and closed-loop regressions; no ROS installation required."""
import numpy as np
import pytest
from control.motion.high_level_control.geometry import quaternion_matrix, reference_pose, rpy_matrix
from control.motion.lateral.kls_lateral_motion_controller_gains import KLS_Lateral_Motion_Controller_Gains
from control.motion.lateral.kls_lateral_motion_controller_refactored import KLS_Lateral_Motion_Controller
from control.motion.lateral.vehicle_parameters import Vehicle_Parameters
from control.motion.lateral.vehicle_state import Vehicle_State


def controller():
    return KLS_Lateral_Motion_Controller(
        Vehicle_Parameters(1.0, np.radians(35), -np.radians(25)),
        KLS_Lateral_Motion_Controller_Gains(1.7, 1.5))


def state(x=0., y=0., yaw=0., vx=2., vy=0.):
    return Vehicle_State(x, y, yaw, vx, vy, 0.)


LINE = np.column_stack((np.linspace(-10, 30, 81), np.zeros(81)))


@pytest.mark.parametrize('y,heading,sign', [(1., 0., 1), (-1., 0., -1),
                                         (0., .2, 1), (0., -.2, -1)])
def test_corrects_position_and_heading(y, heading, sign):
    output = controller().update_steering_angle_control_signal(LINE, state(y=y, yaw=heading))
    assert np.sign(output) == sign  # car left of path -> command right
    assert abs(output) <= 1.


def test_equation_58_and_sideslip():
    control = controller()
    output = control.update_steering_angle_control_signal(LINE, state(y=.1, yaw=.05, vy=.2))
    eh = .05 + np.arctan2(.2, 2.)
    angle = np.arctan(-1.5*np.sin(eh) - 1.5*1.7*.1/2.)
    assert output == pytest.approx(-angle / np.radians(25))
    assert control.eh == pytest.approx(np.degrees(eh))


def test_rotation_and_translation_invariance():
    original = controller().update_steering_angle_control_signal(LINE, state(y=.2, yaw=.1))
    for yaw in [np.pi/2, np.pi, -2.3]:
        basis = rpy_matrix(0, 0, yaw)[:2, :2]
        offset = np.array([40000., -20000.])
        path = LINE @ basis.T + offset
        position = basis @ np.array([0., .2]) + offset
        output = controller().update_steering_angle_control_signal(
            path, state(*position, yaw=yaw+.1))
        assert output == pytest.approx(original, abs=1e-9)


@pytest.mark.parametrize('sign', [-1, 1])
def test_circle_feedforward(sign):
    radius = 10.
    angles = np.linspace(-.3, .3, 101)
    path = np.column_stack((radius*np.sin(angles), sign*radius*(1-np.cos(angles))))
    control = controller()
    control.update_steering_angle_control_signal(path, state())
    assert control.curvature == pytest.approx(sign/radius, rel=.002)
    assert control.steering_angle == pytest.approx(np.arctan(sign/radius), abs=.001)


@pytest.mark.parametrize('path', [[], [[0, 0]], [[0, 0], [0, 0]],
                                  [[0, 0], [float('nan'), 1]]])
def test_invalid_paths(path):
    with pytest.raises(ValueError):
        controller().update_steering_angle_control_signal(path, state())


def test_duplicates_short_path_and_endpoint():
    for position in [0., 1., 2.]:
        assert controller().update_steering_angle_control_signal(
            [[0, 0], [0, 0], [1, 0]], state(x=position)) == pytest.approx(0.)


def test_zero_slow_reverse_nonfinite_and_singular_states():
    control = controller()
    assert control.update_steering_angle_control_signal(LINE, state(vx=0.)) == 0.
    assert control.update_steering_angle_control_signal(LINE, state(y=.1, vx=.2)) > 0.
    for bad in [state(vx=-1.), state(y=float('nan'))]:
        with pytest.raises(ValueError):
            control.update_steering_angle_control_signal(LINE, bad)
    control.path_geometry = lambda *args: (np.array([0., 0.]), np.array([1., 0.]), 1.)
    with pytest.raises(ValueError, match='Frenet'):
        control.update_steering_angle_control_signal(LINE, state(y=1.))


def test_camera_extrinsics_full_rotation():
    body_rotation = rpy_matrix(.1, -.2, np.pi/2)
    mounting = rpy_matrix(.03, .1, -.2)
    body_position = np.array([10., 20., .3])
    offset = np.array([1.2, .1, .6])
    position, rotation = reference_pose(body_position + body_rotation @ offset,
                                        body_rotation @ mounting, offset, mounting)
    np.testing.assert_allclose(position, body_position, atol=1e-12)
    np.testing.assert_allclose(rotation, body_rotation, atol=1e-12)
    with pytest.raises(ValueError):
        quaternion_matrix([0, 0, 0, 0])
    np.testing.assert_allclose(quaternion_matrix([0, 0, 0, 2]), np.eye(3))


@pytest.mark.parametrize('initial_y,initial_yaw', [(1., .2), (-1., -.2)])
def test_bicycle_closed_loop_converges(initial_y, initial_yaw):
    control = controller()
    x, y, yaw, vx, dt = 0., initial_y, initial_yaw, 2., .01
    for _ in range(1000):
        control.update_steering_angle_control_signal(LINE, state(x, y, yaw, vx))
        x += vx*np.cos(yaw)*dt
        y += vx*np.sin(yaw)*dt
        yaw += vx*np.tan(control.steering_angle)*dt
    assert abs(y) < .01
    assert abs(yaw) < .01
