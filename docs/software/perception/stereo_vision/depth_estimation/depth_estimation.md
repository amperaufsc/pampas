# Depth Estimation

Depth estimation is extremely important to the pipeline, since it is the basis for the subsequent module, the Mapper. The real challenge is to obtain the objects positions with as little error as possible, in order to create a reliable global track.

Besides object inference to estimate a cone's position, we have to calibrate and analyse the data from the sensors and make it trustworthy, which is the hard part. In our project, we have searched for several ways to get it right.

## On-Device Processing

Since 2025, we have used an OAK-D-Long-Range from our sponsor [Luxonis](https://www.luxonis.com/) as the main perception sensor; in the past, we used an OAK-D W. It is an all-in-one device with very useful features, such as three stereo baselines, which allow good short- and long-range depth estimation, an Inertial Measurement Unit (IMU), 4 TOPS of processing power, machine learning model support, stereo depth perception with highly configurable filtering.

Below you can check a sample of its error and depth map with a cone track. Note that the maximum depth range parameter was set to 10 meters.

![OAK-D-LR Error (%) x Distance (m)](oak_d_lr_error_x_distance.png)

*Fig: OAK-D-LR on-device depth error*

![OAK-D-LR Depth Map sample](oak_stereo_map_sample.png)

*Fig: OAK-D-LR depth map sample*

## Off-Board Software-Based Processing

In 2025/2, a depth map based on the stereo camera and off-board processing was developed as a Trainee Challenge. The goal was to obtain a fair depth map by software, then analyse it and compare it with the one mainly used. The project was considered successful, but it has plenty of room for improvement, or may even be replaced.

The source code is available on the [PAMPAS GitHub](https://github.com/amperaufsc/pampas) repository and is built on the OpenCV library. The calibration parameters for image rectification were obtained by capturing images of a checkerboard and processing them using MATLAB's Stereo Camera Calibrator tool.

Below you can check a limited sample of its error and depth map with a cone track. Note that the maximum depth range parameter was set to 10 meters.

![Trainee Challenge Error (%) x Distance (m)](challenge_error_x_distance_not_F_version.png)

*Fig: Trainee Challenge depth error*

![Trainee Challenge Depth Map sample](challenge_map_sample.png)

*Fig: Trainee Challenge depth map sample*

#### Observation:
- Note that the Challenge map has less noise and is much smoother. In our tests, we had some problems with the Luxonis map: during an outdoor test, the exposure went too high because of the sunlight, which made the map so noisy that we couldn't get even a minimally decent depth map. With the challenge map it did not happened, but more search have to be done.