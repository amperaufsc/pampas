cmake_minimum_required(VERSION 3.20)
project(control)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 14)
endif()

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(fs_msgs REQUIRED)

add_executable(check_lifecycle_node ros2/check_lifecycle_node.cpp)

# The argument to ament_python_install_package() is the name of the directory
# alongside the CMakeLists.txt that contains the Python file.
ament_python_install_package(${PROJECT_NAME})

ament_target_dependencies(
  check_lifecycle_node
  rclcpp_lifecycle
  fs_msgs
)

install(PROGRAMS
  ros2/motion_control_node.py
  ros2/motion_control_node_life.py
  ros2/kls_control_node.py
  ros2/kls_control_node_life.py
  ros2/kls_test_velocity.py
  ros2/actuator_control_node.py
  ros2/actuator_control_node_sim.py
  ros2/ros_can_publisher.py
  ros2/mouse_control_node.py
  ros2/joystick_control_node.py
  DESTINATION lib/${PROJECT_NAME}
)

install(TARGETS check_lifecycle_node DESTINATION lib/${PROJECT_NAME})

install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(kls_controller test/test_kls.py
    APPEND_ENV PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR} PYTEST_DISABLE_PLUGIN_AUTOLOAD=1)
  ament_add_pytest_test(kls_ros_runtime test/test_ros_runtime.py
    APPEND_ENV PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR} PYTEST_DISABLE_PLUGIN_AUTOLOAD=1)
  ament_add_pytest_test(kls_test_velocity test/test_test_velocity.py
    APPEND_ENV PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR} PYTEST_DISABLE_PLUGIN_AUTOLOAD=1)
  find_package(ament_lint_auto REQUIRED)
  # the following line skips the linter which checks for copyrights
  # comment the line when a copyright and license is added to all source files
  set(ament_cmake_copyright_FOUND TRUE)
  # the following line skips cpplint (only works in a git repo)
  # comment the line when this package is in a git repo and when
  # a copyright and license is added to all source files
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
