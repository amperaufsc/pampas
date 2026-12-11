# Stereo Perception

The Perception module is responsible for detecting the track cones and estimating their 3D position relative to the vehicle, using a stereo camera. Its output is consumed by the Mapper, which builds the global track.

## Purpose

Provide the Mapper with the position and color of every cone visible to the car, with as little error as possible, so that a reliable global track can be created.

## Inputs & Outputs

The module is implemented as a ROS 2 lifecycle node (`perception_lifecycle_node`).

**Inputs**

| Data | Source | Topic | Type |
|---|---|---|---|
| Left image | Stereo camera (OAK-D-Long-Range) | `camera/left` | `sensor_msgs/Image` |
| Right image | Stereo camera (OAK-D-Long-Range) | `camera/right` | `sensor_msgs/Image` |
| Disparity map | Computed directly by the camera (on-device) | `disparity` | `sensor_msgs/Image` |
| Cone detections (bounding boxes) | YOLOv8 node | `inference` | `yolov8_msgs/Yolov8Inference` |

The four topics are synchronized with an `ApproximateTimeSynchronizer` (queue size of 10 and a maximum delay of 1 s), and the processing runs in a single callback with the synchronized messages.

**Parameters**

| Parameter | Description |
|---|---|
| `left_camera_info` | Path to the left camera calibration YAML (`OAKDLR_left.yaml`) |
| `right_camera_info` | Path to the right camera calibration YAML (`OAKDLR_right.yaml`) |
| `set_disparity` | Flag passed to the `DisparityEstimator` (default: `True`) |

**Outputs**

| Data | Destination | Topic | Type |
|---|---|---|---|
| Cone positions (3D), with covariance | Mapper | `track` | `fs_msgs/TrackStampedWithCovariance` |

The output message reuses the header (timestamp and frame) of the left image. The module sends its output only to the Mapper.

## Requirements

- Stereo-based perception.
- Maximum depth range of **10 meters**.
- `TODO`: acceptable position error.
- `TODO`: frame rate and latency.
- `TODO`: target hardware.

## Mapping to FSAE rules

The module is designed for the **FSAE Driverless** competition, in which the track is delimited by cones.

| Rule | Impact on the module |
|---|---|
| `TODO` (e.g., cone colors and sizes) | `TODO` |
| `TODO` (e.g., track width / distance between cones) | `TODO` |
| `TODO` (e.g., expected vehicle speed) | `TODO` |

## Interfaces with other modules

- **YOLOv8 node:** provides the cone detections (`inference`) used by this module.
- **Mapper:** receives the cone positions published on `track`. See the Mapper page: `TODO (link)`.

## Solutions proposed (algorithms)

The pipeline is composed of the following steps:

1. **Image acquisition:** the stereo camera provides the left/right images and the disparity map.
2. **Cone detection:** an object detection model (YOLOv8), running in a separate node, finds the cones in the image and returns a bounding box (BB) for each one.
3. **Synchronization:** the images, the disparity map, and the detections are synchronized by timestamp.
4. **Disparity sampling:** for each detection, a small square window (about 15 pixels per side) centered on the BB is taken from the disparity map. `TODO`: how the window values are combined (e.g., median).
5. **3D position:** the disparity is converted to depth using the camera's focal length and baseline, and combined with the pixel coordinates of the cone to obtain its 3D position. `TODO`: output frame.
6. **Output:** the cone positions are composed into a `TrackStampedWithCovariance` message and published to the Mapper.

Currently, the disparity map is the one computed directly by the camera. For details on the depth sources, their error, and a comparison with the off-board alternative developed in the Trainee Challenge, see [Depth Estimation](depth_estimation/depth_estimation.md).

## Caveats

- In outdoor tests under strong sunlight, the exposure went too high and the on-device depth map became very noisy. See [Depth Estimation](depth_estimation/depth_estimation.md) for more details.
- `TODO`: add other caveats if needed.
