#!/usr/bin/env python3
import yaml
import rclpy
from rclpy.lifecycle import LifecycleNode, State, TransitionCallbackReturn
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
from message_filters import Subscriber, ApproximateTimeSynchronizer
from sensor_msgs.msg import Image
from yolov8_msgs.msg import Yolov8Inference
from fs_msgs.msg import TrackStampedWithCovariance
from cv_bridge import CvBridge
from amp_utils.definitions import get_file_path_from_root
from position_estimation.disparity_estimator import DisparityEstimator

bridge = CvBridge()


class Lifecycle_Perception(LifecycleNode):
    def __init__(self):
        super().__init__('perception_lifecycle_node')

        self.declare_parameter(
            'left_camera_info',
            '/src/amp_perception/perception/config/OAKDLR_left.yaml',
            ParameterDescriptor(
                description='Path to the left camera info YAML file, relative to the repository root.'
            )
        )
        self.declare_parameter(
            'right_camera_info',
            '/src/amp_perception/perception/config/OAKDLR_right.yaml',
            ParameterDescriptor(
                description='Path to the right camera info YAML file, relative to the repository root.'
            )
        )
        self.declare_parameter(
            'set_disparity',
            True,
            ParameterDescriptor(
                description="Defines how the image received on '/disparity' is processed. If true, treats it as a depth map; otherwise, as a disparity map."
            )
        )
        self.declare_parameter(
            'stereo_cam_baseline',
            0.15,
            ParameterDescriptor(
                description="Baseline distance between the stereo camera sensors, in meters."
            )
        )

        self.left_camera_info = None
        self.perception_methods = None
        self.set_disparity = self.get_parameter('set_disparity').value
        self.baseline = self.get_parameter('stereo_cam_baseline').value

        self.add_on_set_parameters_callback(self.params_callback)

        self.get_logger().info("Init done: Perception Unconfigured")

    def on_configure(self, state: State) -> TransitionCallbackReturn:
        try:
            self.get_logger().info("Configuring Perception")

            # Cria os subscribers
            self.img_l_msg = Subscriber(self, Image, "camera/left")
            self.img_R_msg = Subscriber(self, Image, "camera/right")
            self.disparity_msg = Subscriber(self, Image, "disparity")
            self.inference = Subscriber(self, Yolov8Inference, "inference")

            # Cria os lifecycle publishers
            self.track = self.create_lifecycle_publisher(TrackStampedWithCovariance, "track", 10)

            self.left_path = get_file_path_from_root(self.get_parameter('left_camera_info').value)
            self.right_path = get_file_path_from_root(self.get_parameter('right_camera_info').value)
            self.set_disparity = self.get_parameter('set_disparity').value
            self.baseline = self.get_parameter("stereo_cam_baseline").value

            with open(self.left_path) as arquivo:
                self.left_camera_info = yaml.load(arquivo, Loader=yaml.FullLoader)

            self.focal_length = self.left_camera_info["camera_matrix"]["data"][0][0]

            # Instância da classe de métodos do perception
            self.perception_methods = DisparityEstimator(self.left_camera_info, self.set_disparity)

            return TransitionCallbackReturn.SUCCESS

        except Exception as e:
            self.get_logger().warn(f"Configuration failed: {e}")
            return TransitionCallbackReturn.ERROR

    def on_activate(self, state: State) -> TransitionCallbackReturn:
        try:
            self.get_logger().info("Activating Perception")

            super().on_activate(state)

            queue_size = 10
            max_delay = 1
            self.time_sync = ApproximateTimeSynchronizer(
                [self.img_l_msg, self.img_R_msg, self.disparity_msg, self.inference],
                queue_size,
                max_delay
            )

            self.time_sync.registerCallback(self.callback)
            self.get_logger().warn("Perception activated and ready to process data")

            return TransitionCallbackReturn.SUCCESS

        except Exception as e:
            self.get_logger().warn(f"Activation failed: {e}")
            return TransitionCallbackReturn.ERROR

    def on_shutdown(self, state: State) -> TransitionCallbackReturn:
        try:
            self.get_logger().info("Encerrando o nó de percepção com segurança...")

            if hasattr(self, 'track') and self.track is not None:
                self.destroy_publisher(self.track)

            self.img_l_msg = None
            self.img_R_msg = None
            self.disparity_msg = None
            self.inference = None
            self.time_sync = None
            self.perception_methods = None

            return TransitionCallbackReturn.SUCCESS

        except Exception as e:
            self.get_logger().warn(f"Shutdown failed: {e}")
            return TransitionCallbackReturn.ERROR

    def callback(self, img_left_msg, img_right_msg, disparity, inference):
        self.get_logger().debug("Callback called with synchronized messages")
        try:
            cv2disp_map = bridge.imgmsg_to_cv2(disparity)
            cv2img_left = bridge.imgmsg_to_cv2(img_left_msg)

            track = self.perception_methods.get_object_on_map(
                cv2img_left, cv2disp_map, inference.yolov8_inference, self.baseline, self.focal_length
            )

            track = self.perception_methods.track_stamped_with_covariance_msg_compose(
                track, img_left_msg.header
            )

            self.track.publish(track)

        except Exception as e:
            self.get_logger().warn(f"Callback failed: {e}")
            return TransitionCallbackReturn.ERROR

    def on_cleanup(self, state: State) -> TransitionCallbackReturn:
        try:
            self.get_logger().info("Limpando recursos (Unconfiguring)...")

            if hasattr(self, 'track') and self.track is not None:
                self.destroy_publisher(self.track)
                self.track = None

            self.img_l_msg = None
            self.img_R_msg = None
            self.disparity_msg = None
            self.inference = None
            self.time_sync = None
            self.perception_methods = None
            self.left_camera_info = None

            return TransitionCallbackReturn.SUCCESS

        except Exception as e:
            self.get_logger().warn(f"Cleanup failed: {e}")
            return TransitionCallbackReturn.ERROR

    def params_callback(self, params):
        try:
            for param in params:
                if param.name == 'left_camera_info':
                    try:
                        path = get_file_path_from_root(param.value)
                        with open(path) as arquivo:
                            self.left_camera_info = yaml.load(arquivo, Loader=yaml.FullLoader)
                        self.focal_length = self.left_camera_info["camera_matrix"]["data"][0][0]

                        self.perception_methods = DisparityEstimator(self.left_camera_info, self.set_disparity)
                        
                        self.left_path = path
                    except Exception as e:
                        raise ValueError(f"Error while changing left camera info param: {e}")

                elif param.name == 'right_camera_info':
                    self.right_path = get_file_path_from_root(param.value)

                elif param.name == 'set_disparity':
                    self.set_disparity = param.value
                    self.perception_methods = DisparityEstimator(self.left_camera_info, self.set_disparity)
               
                elif param.name == 'stereo_cam_baseline':
                    self.baseline = param.value

            return SetParametersResult(
                successful=True,
                reason="All parameters set"
            )

        except Exception as e:
            return SetParametersResult(
                successful=False,
                reason=f"Error while changing parameters: {e}"
            )


def main(args=None):
    rclpy.init(args=args)
    node = Lifecycle_Perception()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()