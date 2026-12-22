"""ROS-independent geometry: metres, radians, right-handed axes."""
import numpy as np


def quaternion_matrix(quaternion):
    q = np.asarray(quaternion, dtype=float)
    norm = np.linalg.norm(q)
    if q.shape != (4,) or not np.all(np.isfinite(q)) or norm < 1e-9:
        raise ValueError('Invalid XYZW quaternion')
    x, y, z, w = q / norm
    return np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
        [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def rpy_matrix(roll, pitch, yaw):
    cr, sr, cp, sp, cy, sy = (np.cos(roll), np.sin(roll), np.cos(pitch),
                             np.sin(pitch), np.cos(yaw), np.sin(yaw))
    return np.array([[cy*cp, cy*sp*sr-sy*cr, cy*sp*cr+sy*sr],
                     [sy*cp, sy*sp*sr+cy*cr, sy*sp*cr-cy*sr],
                     [-sp, cp*sr, cp*cr]])


def reference_pose(camera_position, camera_rotation, offset, mounting_rotation):
    """T_world_ref = T_world_camera * inverse(T_ref_camera).

    offset: reference -> camera, expressed in reference axes.
    mounting_rotation: published camera-link axes -> reference axes.
    The ORB wrapper already converts optical axes; do not convert them twice.
    """
    rotation = camera_rotation @ mounting_rotation.T
    position = np.asarray(camera_position) - rotation @ np.asarray(offset)
    if not np.all(np.isfinite(position)):
        raise ValueError('Invalid camera position')
    return position, rotation
