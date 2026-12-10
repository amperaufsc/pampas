# Measuring Software Performance

How to measure CPU usage, memory usage, latency and hotspots in the driverless ROS 2 pipeline (Perception, Mapping, Planning, Control, Integration).

## Contents

1. [Before you measure](#1-before-you-measure)
2. [Quick checks with ROS 2 CLI](#2-quick-checks-with-ros-2-cli)
3. [CPU and memory per node](#3-cpu-and-memory-per-node)
4. [CPU profiling and flame graphs](#4-cpu-profiling-and-flame-graphs)
5. [Memory profiling](#5-memory-profiling)
6. [End-to-end latency with ros2_tracing](#6-end-to-end-latency-with-ros2_tracing)
7. [GPU profiling](#7-gpu-profiling)
8. [Reporting results](#8-reporting-results)
9. [Troubleshooting](#9-troubleshooting)
10. [References](#10-references)

---

## 1. Before you measure

Measurements are only useful if they are realistic and repeatable.

**Use the target hardware.** Run on the Driverless Computing Unit, not a laptop, and close anything else that uses CPU or GPU.

**Replay real data.** Use a rosbag recorded on the car (skidpad, autocross or trackdrive) so every run sees the same input:

```bash
ros2 bag play <bag_folder>
```

**Build in release mode with debug info.** Profiling a debug build gives misleading results. Use `RelWithDebInfo` (`-O2 -g`) so the code is optimized but function names remain visible, and keep frame pointers so call stacks are correct:

```bash
colcon build --cmake-args \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DCMAKE_CXX_FLAGS="-fno-omit-frame-pointer"
```

**Name your threads.** Named threads show up in `htop`, `perf` and Nsight, which makes multithreaded nodes much easier to read. Names are limited to 15 characters:

```cpp
#include <pthread.h>
pthread_setname_np(pthread_self(), "percep_lidar");
```

**Find the PID of a node.** Most tools need the process ID:

```bash
pgrep -af <executable_name>      # standalone node
pgrep -af component_container    # composable nodes in a container
```

---

## 2. Quick checks with ROS 2 CLI

First check whether topics run at the expected rate and latency. Topic names below are examples.

```bash
ros2 topic hz    /perception/cones   # publishing rate and jitter
ros2 topic delay /perception/cones   # age of message, from header.stamp
ros2 topic bw    /lidar/points       # bandwidth
```

`ros2 topic delay` only works for messages with a `std_msgs/Header`, and only if the stamp is set at the right moment (for sensor data, at acquisition time).

---

## 3. CPU and memory per node

### Live view: `htop`

```bash
htop -p $(pgrep -d, -f <executable_name>)
```

Press `H` to show individual threads. 100% CPU means one full core.

### Logging over time: `pidstat`

Part of `sysstat` (`sudo apt install sysstat`). Prints CPU and memory every second, so you can see spikes and trends:

```bash
pidstat -t -u -r -p <PID> 1 > perception_load.txt
```

- `-t` per thread
- `-u` CPU usage
- `-r` memory (`RSS` = physical memory in use)

### Plots: `psrecord`

```bash
pip install psrecord matplotlib
psrecord <PID> --interval 0.5 --duration 60 --include-children --plot perception.png
```

Useful for comparing two versions of a node side by side.

---

## 4. CPU profiling and flame graphs

Use this to find **which functions** use the most CPU.

### Install

```bash
sudo apt install linux-tools-common linux-tools-$(uname -r)
git clone https://github.com/brendangregg/FlameGraph
sudo apt install hotspot   # optional GUI
```

### Record

```bash
# 30 s sample of one process, at 999 Hz, with call stacks
perf record -F 999 -g -p <PID> -- sleep 30
```

If stacks look broken (lots of `[unknown]` frames), record with DWARF unwinding instead. Files get much larger:

```bash
perf record -F 999 --call-graph dwarf -p <PID> -- sleep 30
```

For a quick live view without recording:

```bash
perf top -p <PID>
```

### Generate a flame graph

```bash
perf script | ./FlameGraph/stackcollapse-perf.pl | ./FlameGraph/flamegraph.pl > perception.svg
```

Open the `.svg` in a browser; it is interactive (click to zoom, Ctrl+F to search). Or open `perf.data` directly with `hotspot perf.data`.

### Reading a flame graph

- **Width** is the share of CPU time spent in that function, including everything it calls. This is what matters.
- **Height** is just call stack depth.
- **Colors** are random and carry no meaning.
- Look for **wide plateaus at the top**: functions that use a lot of time themselves.

If all nodes run as composable nodes in one container, a single `perf` run covers the whole pipeline.

### Python nodes

`perf` cannot see Python function names. Use `py-spy`:

```bash
pip install py-spy
sudo py-spy record -o mapping.svg --pid <PID> --duration 30   # flame graph
sudo py-spy top --pid <PID>                                   # live view
```

Add `--native` to include C/C++ extensions (NumPy, OpenCV).

---

## 5. Memory profiling

Use `heaptrack` to see where memory is allocated, how much, and how often. Frequent allocations in a hot loop hurt latency even if total memory is fine.

```bash
sudo apt install heaptrack heaptrack-gui

# start the node under heaptrack
ros2 run --prefix 'heaptrack' <package> <executable>

# or attach to a running node
heaptrack --pid <PID>
```

Open the result:

```bash
heaptrack_gui heaptrack.<executable>.<PID>.zst
```

Things to check:

- **Peak memory**: overall footprint.
- **Allocations**: call sites with millions of allocations, usually inside callbacks.
- **Leaked**: memory never freed. Steady growth over a long run also shows in `pidstat`.

---

## 6. End-to-end latency with ros2_tracing

Tools in sections 3 to 5 look at one node at a time. `ros2_tracing` measures **how data flows through the pipeline**: callback durations and the time from a sensor message to the resulting control command. Overhead is low, so it can run on the car.

### Setup

```bash
sudo apt install lttng-tools liblttng-ust-dev python3-lttng python3-babeltrace \
  ros-$ROS_DISTRO-ros2trace ros-$ROS_DISTRO-tracetools-analysis

ros2 run tracetools status   # should print "Tracing enabled"
```

### Record

```bash
ros2 trace -s pipeline -p ~/tracing
```

Start the pipeline and rosbag playback, then stop the trace as prompted. Tracing can also be started from a launch file with the `Trace` action from `tracetools_launch`.

### Analyse

```bash
ros2 trace-analysis convert ~/tracing/pipeline
ros2 trace-analysis process ~/tracing/pipeline
```

`tracetools_analysis` includes Jupyter notebooks for plotting callback durations per node. See the package README.

For end-to-end path latency (e.g. lidar → cones → path → control command), use **CARET**: <https://tier4.github.io/caret_doc/>. Setup takes more work but answers exactly that question.

---

## 7. GPU profiling

Relevant mainly for Perception.

### Utilization

```bash
nvidia-smi dmon      # desktop GPUs
tegrastats           # Jetson
jtop                 # Jetson, nicer UI (pip install jetson-stats)
```

### Timeline: Nsight Systems

Shows CPU threads, CUDA kernels and memory transfers on one timeline. Good for finding idle GPU time and slow host↔device copies.

```bash
ros2 run --prefix 'nsys profile -t cuda,nvtx,osrt --duration=30 -o perception' \
  <package> <executable>
```

Open `perception.nsys-rep` in the Nsight Systems GUI.

Label sections of your code with NVTX so they appear on the timeline:

```cpp
#include <nvtx3/nvToolsExt.h>

nvtxRangePushA("cone_inference");
// ...
nvtxRangePop();
```

---

## 8. Reporting results

Always record the context, or results can't be compared later.

| Field           | Value                |
| --------------- | -------------------- |
| Date            |                      |
| Commit / branch |                      |
| Hardware        | DCU / other          |
| Input           | bag name, event type |
| Build type      | RelWithDebInfo       |

| Node        | Rate (Hz) | CPU mean (%) | CPU peak (%) | RSS (MB) | Callback mean (ms) | Callback max (ms) |
| ----------- | --------- | ------------ | ------------ | -------- | ------------------ | ----------------- |
| Perception  |           |              |              |          |                    |                   |
| Mapping     |           |              |              |          |                    |                   |
| Planning    |           |              |              |          |                    |                   |
| Control     |           |              |              |          |                    |                   |
| Integration |           |              |              |          |                    |                   |

Report **max**, not just mean, for callback durations and latency. Worst-case timing is what causes missed deadlines on track.

Attach flame graphs (`.svg`) and traces to the wiki page or the PR.

---

## 9. Troubleshooting

**`perf`: Permission denied**

```bash
sudo sysctl kernel.perf_event_paranoid=1
```

**Flame graph full of `[unknown]` or hex addresses.** Missing debug symbols or frame pointers. Rebuild with the flags in section 1, or use `--call-graph dwarf`.

**Running in Docker.**

- `perf` needs `--cap-add SYS_ADMIN` (or `--privileged`), and `linux-tools` matching the **host** kernel.
- `py-spy` and `heaptrack --pid` need `--cap-add SYS_PTRACE`.
- LTTng kernel tracing needs `--privileged`; userspace tracing (ROS 2) needs a shared `/dev/shm`.

**Results vary a lot between runs.** Check CPU frequency scaling (`cpupower frequency-info`), thermal throttling (especially on Jetson), and that nothing else is running.

---

## 10. References

Official documentation for each tool. Check these for options and version-specific details.

**ROS 2**

- ROS 2 CLI (`ros2 topic`, `ros2 run`, `ros2 bag`): <https://github.com/ros2/ros2cli>
- colcon build options: <https://colcon.readthedocs.io/>
- ros2_tracing: <https://github.com/ros2/ros2_tracing>
- tracetools_analysis: <https://github.com/ros-tracing/tracetools_analysis>
- CARET: <https://tier4.github.io/caret_doc/>
- C. Bédard, I. Lütkebohle, M. Dagenais, "ros2_tracing: Multipurpose Low-Overhead Framework for Real-Time Tracing of ROS 2", _IEEE Robotics and Automation Letters_, 2022.

**CPU and memory**

- sysstat (`pidstat`): <https://github.com/sysstat/sysstat>
- psrecord: <https://github.com/astrofrog/psrecord>
- perf: <https://perf.wiki.kernel.org/>
- FlameGraph scripts: <https://github.com/brendangregg/FlameGraph>
- Flame graphs explained: <https://www.brendangregg.com/flamegraphs.html>
- B. Gregg, "The Flame Graph", _Communications of the ACM_, 59(6), 2016.
- Hotspot: <https://github.com/KDAB/hotspot>
- py-spy: <https://github.com/benfred/py-spy>
- heaptrack: <https://github.com/KDE/heaptrack>

**GPU**

- Nsight Systems user guide: <https://docs.nvidia.com/nsight-systems/UserGuide/index.html>
- NVTX: <https://github.com/NVIDIA/NVTX>
- jetson-stats (`jtop`): <https://github.com/rbonghi/jetson_stats>
