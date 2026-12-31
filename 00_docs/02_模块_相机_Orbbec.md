# 模块：Orbbec Gemini 335Lg（GMSL2）

> 硬件：Orbbec Gemini 335Lg，GMSL2 接口
> 平台：Jetson Orin（ms-1826），内核 5.15.148-rt-ms
> 驱动：g300.ko 1.2.12 + obc_max96712.ko 1.2.06

---

## 一、快速上手

以下全部是实测走过的路径，命令可直接复制，耗时是实测值。

### 0. 前置条件

```bash
# 相机链路必须是通的
lsmod | grep -E "g300|obc_max96712"      # 两个模块都要有
ls /dev/video12 /dev/video14 /dev/video16 /dev/video18   # 四个节点都要在
journalctl -k | grep "obc_max96712.*locked"   # 解串器要显示某口 locked
```

预期看到 `10-006b: B is locked`（B 口接了相机）。

### 1. 获取 SDK

**官方仓库**：`https://github.com/orbbec/OrbbecSDK_ROS2`

**当前版本**： `v2.10.7`

### 2. 放入工程

```bash
# 目标位置
DEST=~/1207ros/30_ros_ws/src/drivers/OrbbecSDK_ROS2

# 确认三个包的版本
for p in orbbec_camera orbbec_camera_msgs orbbec_description; do
  grep -m1 '<version>' "$DEST/$p/package.xml"
done
# 三个都应是 2.10.7
```

**注意软链**：SDK 的 `.so` 应该是指向 `.so.2` 再指向 `.so.2.10.6` 的软链。如果从 Windows 拷贝或用某些解压工具，软链会变成三个 16 MB 的实体副本（多占 32 MB）。检查并修复：

```bash
cd "$DEST/orbbec_camera/SDK/x64/lib"
ls -la libOrbbecSDK*          # 正常应看到 lrwxrwxrwx
# 如果都是 -rw-r--r--，重建软链：
rm -f libOrbbecSDK.so libOrbbecSDK.so.2
ln -sf libOrbbecSDK.so.2.10.6 libOrbbecSDK.so.2
ln -sf libOrbbecSDK.so.2 libOrbbecSDK.so
chmod 755 libOrbbecSDK.so.2.10.6
```

arm64 目录同样处理。

**验证 SDK 能加载**：

```bash
ldd "$DEST/orbbec_camera/SDK/x64/lib/libOrbbecSDK.so" | grep -c "not found"
# 输出必须是 0
```

### 3. 编译

```bash
cd <工程根>
source 40_config/setup_env.sh
bash 50_scripts/build_ws.sh
```

**实测耗时（Jetson，12 核）**：

```
orbbec_description      3.83s
orbbec_camera_msgs     36.9s
orbbec_camera       3min 23s
──────────────────────────────
合计                4min 00s
```

**产物**：`30_ros_ws/install/`，28 MB。

**注意**：如果 `30_ros_ws` 在 NVMe 上（`/media/user/...`），编译不占 eMMC 根分区。

### 4. 验证设备（不开流）

```bash
ros2 run orbbec_camera list_devices_node
```

**实测输出**：

```
Parsed GMSL Port ID: gmsl2-5
name: Orbbec Gemini 335Lg
pid: 0x080b
serial: CPBHA5300012
connection: GMSL2
firmware version: 1.4.60
usb port: gmsl2-5
device_preset count: 7
  - Default
  - Hand
  - High Accuracy
  - High Density
  - Medium Density
  - Factory Calib
  - Custom
```

**这七行能确认的**：SDK 认到了相机、型号对、序列号对、固件对、连接方式对，并且读出了 7 个深度预设。

### 5. 启动相机（开流）

```bash
ros2 launch orbbec_camera gemini_330_series.launch.py
```

**开流前先确认设备空闲**：

```bash
fuser /dev/video16 /dev/video18 2>/dev/null    # 应该无输出
```

**开流后检查**：

```bash
ros2 node list          # 应看到 /camera/camera
ros2 topic list | grep camera
ros2 topic hz /camera/camera/color/image_raw
```

---

## 二、硬件与链路

### 2.1 信号链路

```
相机 GMSL2
   │ 同轴
MAX96712 解串器（i2c 10-006b，B 口）
   │ CSI-2
nvcsi（tegra nvcsi@15a00000）
   │
tegra-capture-vi:4
   │
/dev/video16  color   (MJPG)  + /dev/video17  metadata
/dev/video18  depth   (Z16)   + /dev/video19  metadata
/dev/video14  ir_l    (GREY)  + /dev/video15  metadata
/dev/video12  ir_r    (GREY)  + /dev/video13  metadata
```

### 2.2 能力（SDK 枚举，共 520 个 profile）

```bash
ros2 run orbbec_camera list_camera_profile_mode_node
```

**按传感器统计：**

| 传感器 | profile 数 | 说明 |
|---|---|---|
| `OB_SENSOR_COLOR` | 336 | 9 种分辨率 × 6 档帧率 × 7 种像素格式 |
| `OB_SENSOR_DEPTH` | 55 | 见下 |
| `OB_SENSOR_IR_LEFT` | 55 | 同深度 |
| `OB_SENSOR_IR_RIGHT` | 55 | 同深度 |
| `OB_SENSOR_ACCEL` | 5 | **IMU 可用**（见第六章）|
| `OB_SENSOR_GYRO` | 5 | **IMU 可用** |

**彩色支持的 9 种分辨率**（每种 5/10/15/20/30/60 fps）：

```
1280x800  1280x720  848x480  640x480  640x400  640x360  480x270  424x240
```

**深度 / 红外支持的分辨率**（每种 5/10/15/20/30 fps）：

```
1280x800  1280x720  848x480  640x480  640x400  640x360  480x270  424x266  424x240
```

**特殊档位：深度 `424x240` 支持 60 fps 和 90 fps。** 这是全机型最高的帧率档。

**深度工作模式：不支持**

```bash
ros2 run orbbec_camera list_depth_work_mode_node
# 输出：Current device not support depth work mode!
```

`list_devices_node` 报的 7 个 `device_preset`（Default / Hand / High Accuracy / High Density / Medium Density / Factory Calib / Custom）是**设备预设**，不是深度工作模式。

### 2.3 三个关键点

**GMSL 相机不走 UVC**。真正干活的是 `g300.ko`（Orbbec 厂商驱动）和 `obc_max96712.ko`（解串器驱动），不是内核的 `uvcvideo`。所以 `lsusb` 里看不到它。

**第二个解串器**：`9-006b` 是同一个包里的第二块 MAX96712，A/B/C/D 四口全程 unlocked，没接相机。

---

## 三、TF 树与坐标系

`/tf_static` 里共 4 个变换：

```
camera_link                                    ← 根节点
  └── camera_depth_frame                t=(0, 0, 0)
        ├── camera_depth_optical_frame  t=(0, 0, 0)
        └── camera_color_frame          t=(-0.0002, -0.0237, 0)
              └── camera_color_optical_frame  t=(0, 0, 0)
```

**三个要点：**

1. **根节点是 `camera_link`**，没有父节点。整机 TF 树需要把它挂到 `base_link` 上。
2. **`camera_color_frame` 挂在 `camera_depth_frame` 下面**，不是直接挂 `camera_link`（D435i 是直接挂，这里是两级）。
3. **`camera_depth_frame → camera_color_frame` 的 y 偏移 -23.7 mm 是彩色与深度传感器的物理基线**。

光学坐标系的约定（`sensor_msgs/Image` 定义里写明）：

```
+x 指向图像右侧
+y 指向图像下方
+z 指向图像平面内部（也就是镜头朝向）
```

所以 `*_optical_frame` 相对 `*_frame` 有一个固定旋转（把 ROS 的 x前-y左-z上 转成 光学 的 z前-x右-y下）。

**验证命令：**

```bash
ros2 run tf2_ros tf2_echo camera_link camera_color_optical_frame
```

---

## 四、数据格式

| 流 | encoding | 分辨率 | step | 每像素字节 | 说明 |
|---|---|---|---|---|---|
| 彩色 | **`rgb8`** | 1280×720 | 3840 | 3 | 已经是 RGB，**不需要做 YUV 转换** |
| 深度 | **`16UC1`** | 848×480 | 1696 | 2 | 16 位无符号，**单位毫米** |

**彩色为什么是 rgb8 而不是 yuv422：** 硬件输出是 YUYV，驱动内部做了转换。

源码证据（`ob_camera_node.cpp`）：

```cpp
// L95  格式映射
{OB_FORMAT_YUYV, FORMAT_YUYV_TO_RGB}, {OB_FORMAT_UYVY, FORMAT_UYVY_TO_RGB},

// L4266-4269  encoding 设置
(format == OB_FORMAT_YUYV || format == OB_FORMAT_UYVY || ...)
    encoding_[stream_index] = sensor_msgs::image_encodings::RGB8;
```

**代价**：YUYV 是 2 字节/像素，RGB8 是 3 字节/像素，**带宽增加 50%**。这可能是彩色帧率上不去的原因之一。

**解析数据的公式：**

```python
# 彩色
rgb = np.frombuffer(msg.data, dtype=np.uint8).reshape(msg.height, msg.width, 3)

# 深度（单位：毫米）
depth_mm = np.frombuffer(msg.data, dtype=np.uint16).reshape(msg.height, msg.width)
```

---

## 五、时间参数

| 参数 | 本工程默认值 | brain 的 camera.yaml | 差异 |
|---|---|---|---|
| `time_domain` | **`global`**（设备时钟） | **`system`**（主机时钟） | **不一致，需改** |
| `enable_frame_sync` | `True` | `True` | 一致 |
| `enable_sync_host_time` | `False` | 未设 | 本工程未开 |
| `sync_mode` | `standalone` | 未设 | — |
| `time_sync_period` | `6.0` | 未设 | — |
| `enable_sync_output_accel_gyro` | `False` | `True` | 不一致 |

**`time_domain=global` 的后果**：时间戳来自设备内部时钟，与主机时间有未知偏差。brain 的 `camera.yaml` 注释：

> 使用主机系统时间打 stamp，与雷达/六维力及 healthcheck 的主机时钟对齐。
> global 为设备全局时标，实测可相对主机偏数秒，易触发 JB-07-2007。

**要改的话：**

```bash
ros2 launch orbbec_camera gemini_330_series.launch.py \
  uvc_backend:=v4l2 \
  time_domain:=system \
  enable_sync_host_time:=true
```

**这条尚未在本工程验证。**

## 六、IMU

### 6.1 可用性：可用，但不走 IIO

**判断方法很重要——查错地方会得出错误结论。**

```bash
# 错误方法：查 IIO 设备（得到 0 个，会误判为不可用）
ls /sys/bus/iio/devices/iio:device*
# 0

# 正确方法：查 SDK 的 profile
ros2 run orbbec_camera list_camera_profile_mode_node | grep -E "ACCEL|GYRO"
# OB_SENSOR_ACCEL profile: ...   (5 个)
# OB_SENSOR_GYRO  profile: ...   (5 个)
```

**IMU 通过 Orbbec SDK 自己的路径访问，不是 Linux 的 IIO 子系统。**

### 6.2 开启方法

IMU **默认关闭**，必须显式开启：

```bash
ros2 launch orbbec_camera gemini_330_series.launch.py \
  uvc_backend:=v4l2 \
  enable_accel:=true \
  enable_gyro:=true \
  enable_sync_output_accel_gyro:=true
```

### 6.3 话题名（和直觉不一样）

| 话题 | 类型 | 说明 |
|---|---|---|
| **`/camera/gyro_accel/sample`** | `sensor_msgs/msg/Imu` | **合并的 IMU 数据** |
| `/camera/accel/imu_info` | — | 加速度计信息 |
| `/camera/gyro/imu_info` | — | 陀螺仪信息 |

**注意：**

- 不叫 `/camera/imu`
- 也不是分开的 `/camera/accel/sample` 和 `/camera/gyro/sample`
- `enable_sync_output_accel_gyro:=true` 时，两路**合并成一个话题** `/camera/gyro_accel/sample`

### 6.4 实测参数

```
陀螺仪    量程 1000 dps    采样率 200 Hz
加速度计  量程 4 g         采样率 200 Hz

实测发布频率：172.4 / 170.7 Hz（目标 200 Hz，达成约 85%）
```

启动日志原文：

```
stream gyro full scale range 1000dps sample rate 200hz
stream accel full scale range 4g sample rate 200hz
start accel stream with range: 4g,rate:200hz, and start gyro stream with range:1000dps,rate:200hz
```

### 6.5 数据验证（静止状态）

```
frame_id = camera_accel_gyro_optical_frame

orientation:            x=0 y=0 z=0 w=1，orientation_covariance[0]=-1.0（不提供姿态）

angular_velocity:       x=-0.0117   y=-0.00053   z=-0.00053   rad/s
linear_acceleration:    x= 0.139    y=-9.654     z=-1.592     m/s²
```

**物理检验：**

| 检验项 | 计算 | 结论 |
|---|---|---|
| 重力模长 | sqrt(0.139² + 9.654² + 1.592²) = **9.79 m/s²** | 对比 9.81，误差 0.2% ✓ |
| y 轴 | -9.654 | y 轴朝下，与光学坐标系约定一致 ✓ |
| x 轴 | 0.139 | 接近 0，相机基本水平 ✓ |
| z 轴 | -1.592 | 有静态偏移，**需标定** |
| 角速度 x | -0.0117 rad/s = -0.67 °/s | 静止零偏，**需标定** |

**结论：IMU 数据可信，但存在零偏，用于的姿态推算前必须标定。**

### 6.6 尚未验证

- IMU 与图像的时间戳是否同源（硬件同步精度）
- IMU 噪声密度、零偏稳定性（Allan 方差）
- 加速度计 z 轴 -1.592 的静态偏移是否来自安装倾角
- 采样率为什么只达成 85%（200 → 170）

---

## 七、版本与来源

| 项 | 值 |
|---|---|
| ROS 包版本 | 2.10.7（三个包一致） |
| SDK 版本 | libOrbbecSDK.so.2.10.6 |
| 来源 | `github.com/orbbec/OrbbecSDK_ROS2` 分支 v2-main 快照 |
| 下载日期 | 2026-12-21 |
| 相机序列号 | CPBHA5300012 |
| 相机固件 | 1.4.60 |

**版本对照（其他机器的对照用）**：

```
brain（一代机）   包 2.8.7 / SDK 2.8.6
官方 tag 序列     v1.5.21 v1.5.22 v2.0.7 ... v2.8.6 v2.9.3 v2.10.6 v2.10.7 v2.10.11
                 注意：没有 v2.8.7 这个 tag，brain 的 2.8.7 是未发版的提交
```

---

## 八、怎么看图像

板子通常不接显示器。有三种方式能实时看到画面。

### 方式 1：web_video_server + 浏览器（推荐）

**装一次：**

```bash
echo admin | sudo -S apt-get install -y ros-humble-web-video-server
```

**启动：**

```bash
# 终端 1：相机
source 40_config/setup_env.sh
ros2 launch orbbec_camera gemini_330_series.launch.py uvc_backend:=v4l2

# 终端 2：视频服务（必须和相机同一个 ROS_DOMAIN_ID）
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=199
ros2 run web_video_server web_video_server --ros-args -p port:=8080 -p address:=0.0.0.0
```

**浏览器打开：**

```
http://<板子IP>:8080/stream?topic=/camera/color/image_raw
http://<板子IP>:8080/stream?topic=/camera/depth/image_raw
http://<板子IP>:8080/                                   ← 话题列表首页
```

**可选 URL 参数：**

```
&quality=50       JPEG 质量（默认 80）
&width=640        缩放宽度
&fps=15           降帧率
&type=ros_compressed   直接用话题里的压缩数据，不重新编码
```

**原理：** web_video_server 是独立的 ROS 节点，启动后：
1. 监听 HTTP 端口
2. 收到请求时遍历 DDS 域里所有 `sensor_msgs/Image` 话题
3. 对指定话题建订阅，每帧编码 JPEG，用 `multipart/x-mixed-replace` 连续推送
4. 浏览器对这个 MIME 类型原生支持，`<img>` 会自动更换每一帧

**实测行为：**

```
域里新发布一个 /test_cam/image_raw
  → 首页立刻多出一项，无需重启服务
  → 单独访问该话题的流，HTTP 200 正常
```

### 方式 2：OrbbecViewer（官方 GUI，需要显示器或 VNC）

```bash
~/OrbbecViewer_v2.9.3_*/OrbbecViewer
```

**注意：它直接用 libOrbbecSDK 打开 V4L2 设备，和 `orbbec_camera` 节点互斥，不能同时开流。**

### 方式 3：录包/存图后拷走

```bash
# 录包
ros2 bag record -o 70_data/bag_$(date +%H%M%S) \
  /camera/color/image_raw /camera/depth/image_raw /camera/color/camera_info

# 存单帧快照（web_video_server 提供的接口）
curl -o frame.jpg "http://localhost:8080/snapshot?topic=/camera/color/image_raw&type=jpeg"
```

**`image_view` 的两个现成工具对这台相机不适用：**

```
image_saver      报错 Unable to convert 16UC1 image to bgr8（深度是 16 位单通道）
extract_images   对 compressed 话题不产文件
```

---

## 九、帧率现状与测量方法

### 9.1 同日多次测量（同一台机器、同一配置）

| 时间 | 配置 | 彩色 fps | 深度 fps |
|---|---|---|---|
| 14:45 | 仅图像 | 25.1 | 29.0 |
| 15:57 | 图像 + IMU | 29.0 | 30.0 |
| 16:02 | 仅图像 | 29.0 | 30.0 |
| 16:03 | 图像 + IMU | 25.2 | 29.0 |

**同一配置两次测量相差 4 fps。**

### 9.2 对照实验：与 IMU 无关

同一时段、只改 IMU 开关：

```
实验 A（不开 IMU）:  彩色 29.037   深度 30.010
实验 B（开 IMU）:    彩色 25.183   深度 28.986
```

看起来"开 IMU 会掉帧"，但**实验 A 的配置在 14:45 测是 25.1**。
**结论：不是 IMU 的影响，是测量本身不稳定。**

### 9.3 测量方法学（教训）

**单次 `ros2 topic hz` 测 15 秒的结论不可信。**

正确做法：

```bash
# 1. 观察窗口至少 60 秒
ros2 topic hz /camera/color/image_raw

# 2. 每种配置至少重复 3 次（每次重启节点）
# 3. 记录 average / min / max / std dev
```

**关键指标是 `std dev`，不是 average：**

```
average rate: 29.023
  min: 0.030s max: 0.067s std dev: 0.00624s window: 30
                                   ↑ 帧间隔抖动 6.24 ms
```

`min 0.030s / max 0.067s` 意味着帧间隔从 30 ms 抖到 67 ms —— **超过一倍的变化**。

### 9.4 待查问题

| # | 问题 | 状态 |
|---|---|---|
| 1 | 彩色帧率为什么在 25–29 之间波动 | 未查 |
| 2 | 是否与驱动内部 YUYV→RGB 转换有关（带宽 +50%）| 未查 |
| 3 | 640×480 及更低分辨率能否稳定 30 fps | 未查 |
| 4 | 深度 `424x240@90fps` 能否达成 | 未查 |
| 5 | 关闭 IMU 是否能减少抖动（需长窗口复测）| 未查 |
| 6 | 硬件触发（`enable_gmsl_trigger`）能否消除波动 | 未查，需切 DTB |

---

## 十、设备预设对比（7 个预设实测）

### 10.1 预设怎么切换

**只能在启动时指定：**

```bash
ros2 launch orbbec_camera gemini_330_series.launch.py \
  uvc_backend:=v4l2 \
  device_preset:="High Accuracy"
```

日志确认：

```
[INFO] [camera.camera]: Loaded device preset: High Accuracy
```

**不能运行时改：**

```bash
ros2 param set /camera/camera device_preset "High Accuracy"
# 报错：Parameter device_preset can not be changed in runtime.
```

**`color_preset` 是无效参数**，设备不支持：

```
[WARN] [camera.camera]: Color preset is not supported by this device
```

### 10.2 七个预设的实测对比

同一场景、相机不动，逐个切换预设采集一帧深度图统计。

| preset | 有效像素 | 中位数 mm | 中心 mm | p99 mm | 标准差 mm |
|---|---|---|---|---|---|
| **high_density** | **64.1%** | 2502 | 398 | 10793 | 1545 |
| medium_density | 49.7% | 2615 | 398 | 12522 | 1648 |
| default | 48.6% | 2612 | 399 | 11993 | 1626 |
| custom | 48.4% | 2615 | 398 | 11455 | 1549 |
| **high_accuracy** | 39.1% | 2601 | 398 | **5181** | **1365** |
| hand | 36.2% | 2607 | 398 | 11506 | 1512 |
| factory_calib | — | — | — | — | **采集失败（no frame）** |

![设备预设对比](figs/ch_camera_preset_compare.png)

原始数据：`70_data/preset_compare/preset_summary.csv` 与各预设的 `*_stat.json`

### 10.3 三条结论

**① High Density 空洞最少**

有效像素 64.1%，比 Default 的 48.6% 高 15.5 个百分点。
代价是中位数最低（2502 mm）——可能填充了更多推测像素。

**② High Accuracy 主动剪掉远距离**

p99 只有 5181 mm，其他预设都在 11000–12500 mm 量级，标准差也最小（1365 mm）。

**这是"高精度"的真实含义：牺牲远距离覆盖，换取可信范围内的准确度。**

**③ 中心目标所有预设都一致**

中心点深度 398–399 mm，六个预设全部相同。
说明**预设切换只影响远处和边缘，不影响近距离中心的可信度**。

### 10.4 局限（重要）

- **单次采集**，没有重复测量，**不能作为精度结论**
- **场景未标定**：不知道中心那 398 mm 是什么物体，中位数 2600 mm 是什么背景
- **Factory Calib 采不到帧**，原因未查
- 只统计了有效率和分布，**没有做绝对精度测量**（那需要平面目标和已知距离）

### 10.5 采集脚本

`50_scripts/diagnose/snap_depth.py`

```bash
python3 50_scripts/diagnose/snap_depth.py <输出目录> <标签>
```

输出三个文件：`<标签>_depth16.png`（16 位原始）、`<标签>_depth_vis.png`（可视化）、`<标签>_stat.json`（统计）
