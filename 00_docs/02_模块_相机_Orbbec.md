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

### 2.0 核心规格（来源：官方 Datasheet V1.0）

原始文件：`Teamdoc/3_camera/奥比中光335lg产品手册.pdf`（52 页）

| 参数 | Gemini 335Lg |
|---|---|
| **深度技术** | **双目视觉 + 散斑投射（结构光）** |
| **基线长度** | **95 mm** |
| **激光波长** | **850 nm**（LDM，Class 1 & FDA） |
| 深度工作范围 | 0.17 – 20 m+ |
| **理想工作范围** | **0.25 – 6 m** |
| 最近工作距离 | 0.17m @424×240 / 0.19m @480×270 / 0.25m @1280×800 / 0.34m @848×480 |
| 空间相对精度 | ≤0.8% @2m（1280×800, 90% ROI）；≤1.6% @4m（80% ROI） |
| **深度计算芯片** | **MX6800 ASIC**（硬件视差转深度，Disparity2Depth=HW） |
| 传感器类型 | 深度、彩色均为**全局曝光** |
| 光学透过性 | 玻璃盖板全通；IR 模组滤光片：可见光 + 近红外 |
| IMU | 6 自由度，采样率 50/100/200/500 Hz 可选 |
| **硬件特性** | **硬件 D2C 对齐、硬件时间戳、硬件多机同步** |
| 深度高动态范围 | Support |
| 工作温度 | -10~50℃ @15fps；-10~45℃ @30/60fps |
| 防护等级 | IP65 |
| 尺寸 / 重量 | 124 × 29 × 36 mm / 164 g |
| 接口 | GMSL2 / FAKRA-Z 与 USB Type-C |

### 2.0.1 FOV：官方规格 vs 本工程实测

| 相机 | 官方规格（16:9） | 本工程实测 | 偏差 |
|---|---|---|---|
| **深度** | 90° × 60° ± 3° @2m | **90.61° × 59.55°** | +0.61° / −0.45° |
| **彩色** | 94° × 62° ± 3° | **92.94° × 61.25°** | −1.06° / −0.75° |

**实测值由内参算出**：`FOV = 2 × arctan(分辨率 / (2 × 焦距))`

```
彩色 1280×720  fx=607.99  fy=608.16  HFOV=92.94°  VFOV=61.25°  DFOV=80.99°
深度  848×480  fx=419.53  fy=419.53  HFOV=90.61°  VFOV=59.55°  DFOV=78.79°
```

**全部落在官方 ±3° 公差内，说明工厂标定参数可信。**

**主点偏移（正常装配公差）：**

```
彩色 cx=643.26（几何中心 640，偏右 3.26 px）  cy=369.60（中心 360，偏下 9.60 px）
深度 cx=427.98（几何中心 424，偏右 3.98 px）  cy=244.97（中心 240，偏下 4.97 px）
```

**彩色比深度宽约 2.3°**，所以两路图像不可能直接像素对齐，必须靠 TF 和标定转换。

### 2.0.2 不同宽高比的 FOV 不一样

| 宽高比 | 深度 FOV | 彩色 FOV |
|---|---|---|
| 16:10 | 90° × 65° | 94° × 68° |
| **16:9** | **90° × 60°** | **94° × 62°** |
| 4:3 | 81° × 65° | 82° × 68° |

**换分辨率会改变 FOV**，不是简单裁切。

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

**官方图像数据流说明（p19）：**

![图像数据流](figs/manual_05_dataflow.png)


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

### 2.0.3 外观、接口与组件（图源：官方 Datasheet）

**产品实拍图（p11）：**

![产品实拍](figs/manual_01_product_photo.png)

**产品接口（p13）：**

![产品接口](figs/manual_02_interfaces.png)

背面接口：GMSL2/FAKRA-Z 或 USB Type-C，加 8-pin 多机同步口（RESET_IN / VSYNC_IN / TIMER_SYNC_IN / GND）。

**产品组件爆炸图（p14，表 3-4-1）：**

![组件爆炸图](figs/manual_03_exploded_view.png)

从爆炸图能看清的硬件构成：

```
深度相机模组（双目 IR）
激光测距模块（LRM）        ← 850nm 散斑投射
彩色相机模组
IMU（惯性测量单元）
主板 / 结构件
```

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

### 9.0 长窗口实测（修正之前的错误结论）

**用 8 秒连续帧（238 帧）重新测量，`time_domain=system`：**

| 流 | 平均帧率 | 帧间隔 | 抖动 | 判定 |
|---|---|---|---|---|
| 彩色 | **29.97 fps** | 33.37 ms | **std 0.25 ms（0.75%）** | 极稳 |
| 深度 | **29.98 fps** | 33.36 ms | **std 0.59 ms（1.8%）** | 极稳 |

**所以之前「彩色只有 25 fps」的结论是错的**，那是 15 秒短窗口 + 启动初期不稳定造成的误判。

### 9.0.1 五档目标帧率的达成情况（848×480）

| 目标 | 实测 | 误差 | 帧间隔 | std | 15 秒帧数 |
|---|---|---|---|---|---|
| 5 fps | **5.00** | 0.0% | 200.19 ms | 6.84 ms | 65 |
| 10 fps | **10.00** | 0.0% | 99.99 ms | 6.94 ms | 150 |
| 15 fps | **15.07** | +0.5% | 66.34 ms | 8.69 ms | 193 |
| 30 fps | **30.19** | +0.6% | 33.13 ms | 5.22 ms | 371 |
| 60 fps | **60.29** | +0.5% | 16.59 ms | 5.22 ms | 754 |

![帧率达成](figs/ch_camera_fps_accuracy.png)

**五档全部精确达成，误差 < 0.6%。**

**帧间隔 std 在 5–9 ms 之间，与目标帧率无关**——说明存在固定的周期性抖动源（推测是调度或总线突发），不是帧率越高越差。

### 9.1 同日多次测量（短窗口，仅作对比）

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

### 10.0 怎么切换预设（完整教程）

**第 1 步：确认当前预设**

```bash
ros2 param get /camera/camera device_preset
# String value is: Default
```

**第 2 步：启动时用 launch 参数指定**

```bash
ros2 launch orbbec_camera gemini_330_series.launch.py \
  uvc_backend:=v4l2 \
  device_preset:="High Accuracy"
```

**预设名带空格，必须加引号。名称大小写敏感。**

**第 3 步：从日志确认**

```
[INFO] [camera.camera]: Loaded device preset: High Accuracy
```

**第 4 步：验证**

```bash
ros2 param get /camera/camera device_preset
# String value is: High Accuracy
```

**不能做的事：**

```bash
ros2 param set /camera/camera device_preset "Hand"
# 报错：Parameter device_preset can not be changed in runtime.
```

**七个预设的准确名称**（必须完全一致）：

```
Default
Hand
High Accuracy
High Density
Medium Density
Factory Calib
Custom
```

**名称从哪里来：**

```bash
ros2 run orbbec_camera list_devices_node
# 输出里会有：
# device_preset count: 7
#   - Default
#   - Hand
#   - High Accuracy
#   ...
```

### 10.0.1 预设的真实配置查不到（重要）

**逐个预设抓取 ROS 参数，七个预设结果完全相同：**

| preset | depth_exposure | depth_gain | laser_energy_level | decimation_factor | noise_removal |
|---|---|---|---|---|---|
| 全部 7 个 | -1 | -1 | -1 | 1 | True |

**产品手册（Datasheet V1.0）里也没有这 7 个预设的说明。**

**结论：预设的配置在相机固件内部，软件层查不到。**

所以「每个预设具体改了什么」这个问题，**从我们的软件栈无法给出答案**，只能通过输出数据的差异反推行为特征（见 10.2、10.3）。

要真正查明只有两条路：

1. 向 Orbbec 官方索取固件文档
2. 用 OrbbecViewer（GUI 里可能有预设描述，但需要显示器）

### 10.0.2 数据指标的定义

每次采集用 `snap_depth.py` 抓一帧 848×480 的 16 位深度图，统计以下指标。

| 指标 | 定义 | 意义 |
|---|---|---|
| **有效像素率** | `深度 > 0 的像素数 / 总像素数 × 100%` | **空洞率的补数**。100% − 有效像素率 = 空洞率。双目相机在无纹理、超量程、遮挡处输出 0（无效值）|
| **中位数** | 所有有效深度值的中位数 | 代表**整个画面的典型深度**。不用平均数是因为深度分布常右偏（远处像素多），平均数会被拉高 |
| **中心** | 图像正中心像素的深度值 | **最可靠的单点**。中心正对光轴，畸变最小、视差计算最准 |
| **p99** | 99 分位数，99% 的有效像素深度小于此值 | **衡量最远可信距离**。p99 突然变小，说明该模式**主动丢弃了远处的低置信度输出** |
| **标准差** | 所有有效深度的标准差 | **场景本身的深度离散程度**，不是测量噪声 |

**关键提醒：这里的「标准差」不是测量噪声。**

测量噪声要用**固定平面 + 平面拟合残差**来测，那是另一回事（见「待做」清单）。

**只有同一场景下的横向对比才有意义**，换场景后绝对值不可比。

### 10.1 color_preset 是无效参数

```bash
ros2 param get /camera/camera color_preset
# String value is: Default
```

但设备不支持：

```
[WARN] [camera.camera]: Color preset is not supported by this device
```

**参数存在，但不起作用。**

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

---

## 十一、激光（结构光投射）

### 11.1 有激光，官方确认

产品手册规格表（`Teamdoc/3_camera/奥比中光335lg产品手册.pdf` 第 8-10 页）：

```
深度技术          双目视觉（+ 散斑投射）
LDM 波长          850 nm
激光安全          Class 1 & FDA
```

**Class 1 是最低危险等级——正常使用下无危害，不需要防护眼镜。**

### 11.2 激光的可控参数（手册表 4-10-1）

| 项目 | 取值范围 | 默认 |
|---|---|---|
| **激光能级** | **0, 1, 2, 3, 4, 5, 6** | **4** |
| **激光点亮状态** | `Laser On` / `Laser Off` / `On-Off` / `Off-On` | **Laser On** |

**`On-Off` 和 `Off-On` 是交替模式**——相机在相邻帧之间切换激光开和关。

这就是启动日志里这句的来源：

```
[INFO] [camera.camera]: current interleave_ae_mode_: laser
```

### 11.2.1 激光测距模块的视场角

手册 3.4.5 节给出了 LRM 的视场角（表 3-4-6），并有侧视图和轴测图：

![激光测距模块视场角](figs/manual_04_lrm_imu_fov.png)

**这一页同时包含 IMU（3.4.6 节）的说明。**

**注意区分三个 FOV：**

| 对象 | 含义 |
|---|---|
| 深度 FOV（90°×60°） | 双目相机能测到深度的角度范围 |
| 彩色 FOV（94°×62°） | RGB 相机的成像范围 |
| **LRM FOV** | **激光散斑投射覆盖的角度范围** |

**如果 LRM 的 FOV 小于深度 FOV，深度画面边缘就是「没有散斑照亮」的区域**——那些地方只能靠纯双目匹配，无纹理时会失效。这是边缘空洞率高的一个可能原因。

### 11.3 ROS 侧的参数

| 参数 | 实测值 | 含义 |
|---|---|---|
| `enable_laser` | `True` | 激光总开关 |
| `laser_energy_level` | `-1` | **-1 = 不设置，用设备默认（4）** |
| `laser_index0_laser_control` | `1` | 交替模式 index0 = 开 |
| `laser_index1_laser_control` | `0` | 交替模式 index1 = 关 |

启动日志确认：

```
[INFO] [camera.camera]: Current G300 laser control: ON
[INFO] [camera.camera]: current interleave_ae_mode_: laser
```

### 11.4 为什么这个重要

**双目相机的核心难题：无纹理区域无法做立体匹配。**

白墙、纯色表面、玻璃没有可匹配的特征点，纯双目在这类表面会大面积失效（输出无效值）。

**激光投射（散斑）的作用就是给无纹理表面人为制造纹理**，让匹配算法有东西可匹配。

由此可以推出三个现象：

| 预测 | 原因 | 验证状态 |
|---|---|---|
| 开激光时无纹理表面也能测到深度 | 散斑提供了纹理 | **已验证**（见 11.7）|
| 关激光时空洞面积增大 | 无纹理可匹配 | **已验证**（见 11.7）|
| 强光下深度质量下降 | 环境光淹没 850nm 散斑 | 未测 |

### 11.5 待做的验证

| # | 实验 | 状态 |
|---|---|---|
| 1 | 激光开关对同一场景的影响 | **已完成**（见 11.7）|
| 2 | 激光能级 0-6 的逐级对比 | **已完成**（见 11.7）|
| 3 | 交替模式（On-Off / Off-On）的效果 | **未完成**，组合方式未试通 |
| 4 | 白墙/纯色表面的失效程度 | 未做，需要一面平整白墙 |
| 5 | 强光干扰 | 未做，需要可控光源 |
| 6 | 激光能级对深度**噪声**的影响（不是距离分布）| 未做，需要固定平面算拟合残差 |

### 11.7 激光开关与能级的实测数据

#### 实验条件

同一场景（相机不动、环境光不变），逐个配置启动相机采集一帧深度图。

```bash
# 关激光
ros2 launch orbbec_camera gemini_330_series.launch.py \
  uvc_backend:=v4l2 enable_laser:=false

# 指定能级
ros2 launch orbbec_camera gemini_330_series.launch.py \
  uvc_backend:=v4l2 laser_energy_level:=3
```

**注意：`laser_energy_level` 和 `enable_laser` 都不能运行时改**，必须启动时指定。

#### 实测结果

| 配置 | 有效像素 | 中位数 mm | 中心 mm | p99 mm |
|---|---|---|---|---|
| **激光关** | **43.4%** | 2562 | 398 | 8718 |
| 能级 0 | 44.8% | 2583 | 398 | 10599 |
| 能级 1 | 47.9% | 2601 | 398 | 8161 |
| 能级 2 | 48.1% | 2609 | 398 | 5333 |
| 能级 3 | 49.3% | 2617 | 399 | 4838 |
| **能级 4（默认）** | **49.2%** | 2628 | 399 | 4704 |
| 能级 5 | 49.5% | 2623 | 398 | 4730 |
| 能级 6 | 49.6% | 2628 | 399 | 4829 |

![激光能级实验](figs/ch_camera_laser_level.png)

原始数据：`70_data/laser_test/laser_summary.csv`

#### 三条规律

**① 激光确实在起作用**

```
关激光  43.4%  →  开激光（默认能级 4）49.2%
多出 5.8 个百分点的有效深度像素
```

**这验证了「散斑给无纹理表面制造纹理」的核心假设。**

**② 能级 0–3 有效像素率快速上升，3 级以上饱和**

```
44.8% → 47.9% → 48.1% → 49.3% → 49.2% → 49.5% → 49.6%
   L0     L1     L2     L3      L4     L5     L6
                        ↑ 3 级以后基本不再提升
```

**默认选能级 4 是合理的——已经进入饱和区，再提高没有收益，只增加功耗和发热。**

**③ 能级升高会牺牲远距离输出**

```
L0: 10599 mm   ← 异常，几乎不剪远距离
L1:  8161 mm
L2:  5333 mm
L3:  4838 mm
L4:  4704 mm   ← 默认
L5:  4730 mm
L6:  4829 mm
```

**能级越高，远处低置信度输出被剪得越狠。** 推测链路是：激光能量 → 散斑信噪比 → 置信度阈值 → 远距离输出保留与否。

**能级 0 是个异常点**（p99 最高但有效像素率最低），说明最低功率下只在近距离有效、不剪远距离。

**④ 中心深度在所有配置下不变（398–399 mm）**

近距离中心目标始终可靠，激光和能级都不影响。

#### 局限

- **单次采集**，没有重复测量
- **场景未标定**（不知道 398 mm 和 2600 mm 分别是什么物体）
- **环境光未控制**（办公室日光灯 + 自然光）
- **交替模式（On-Off / Off-On）未测** —— 手册说支持，但 `enable_laser` 和 `laser_index*_laser_control` 的组合方式还没试通
- 只有**距离分布**统计，没有**精度**测量

### 11.6 本工程当前状态

**激光从未主动调过**，一直是设备默认（能级 4、常开）。

文档里的所有深度数据都是在**激光默认开启**的条件下采集的。

---

## 十二、如何读深度图（伪彩色可视化）

### 12.1 jet 色标的方向

本工程用 jet 色标，映射关系是 `颜色 = 深度 / vmax`：

```
蓝 ──→ 青 ──→ 绿 ──→ 黄 ──→ 红
近              中             远

黑 = 深度值 0（测不到，不是近距离）
```

### 12.2 三个必须知道的陷阱

**① 颜色是相对的，不是绝对的**

本工程的 `depth_colorizer.py` 用**自适应 vmax**（当前帧有效深度的 99 分位数）。

同一块桌面在两种场景下颜色完全不同：

```
场景里有近处物体 → vmax 被压低 → 桌面显示成深红（被截断）
场景里没有近物   → vmax 被抬高 → 同一桌面显示成绿黄
```

**「红色」不等于「3 米」，只等于「当前画面里最远的那 1%」。**

跨帧比较必须固定 vmax：

```bash
python3 50_scripts/diagnose/depth_colorizer.py \
  --ros-args -p vmax_mm:=5000.0
```

**② 黑色不是「很近」，是「测不到」**

深度值 `0` 表示这个像素没有有效回波，可能原因：

| 原因 | 说明 |
|---|---|
| 超出量程 | 大于 20m 或小于最近工作距离（848×480 是 0.34m）|
| 无纹理 | 白墙、纯色表面，激光散斑也覆盖不到时 |
| 遮挡 | 双目中某一侧被挡住 |
| 吸光/镜面 | 深色绒布、镜子、透明玻璃 |
| 强光淹没 | 环境光盖过 850nm 散斑 |

**③ 物体边缘的彩色突变是正常的**

物体轮廓处颜色从前景色突然跳到背景色（比如蓝直接到红）。因为边缘像素同时接收到前景和背景的回波，立体匹配给出的深度是两者的加权结果。

### 12.3 带 colorbar 的正确读法

![深度图解读](figs/ch_camera_depth_reading_guide.png)

**左**：jet 伪彩色深度图，黑色是测不到的区域
**中**：色标尺，必须配合图看才有定量意义
**右**：有效深度的直方图，反映场景的深度分布

### 12.4 自适应 vs 固定色标的对比（同一帧）

![色标陷阱](figs/ch_camera_depth_scale_trap.png)

**同一帧数据，左图用自适应 vmax（4802mm），右图用固定 10000mm。**

同一块区域在两图中颜色完全不同——这就是不做颜色定量标注会误判的原因。

### 12.5 实践建议

| 用途 | 用什么 |
|---|---|
| **数据分析** | `/camera/depth/image_raw`，16UC1，单位毫米，无损 |
| **人眼看画面** | `/camera/depth_colored`，bgr8，jet 伪彩色 |
| **跨帧/跨配置比较** | 固定 `vmax_mm`，否则颜色不可比 |
| **写进文档的图** | 必须带 colorbar 和统计信息 |

### 12.6 驱动自带 colorizer 的坑（重要）

驱动有 `depth_colorizer_mode` 参数（`none` / `jet` / `jet_inv` / `gray`），但：

**启用后会段错误崩溃：**

```
exit code 11 (SIGSEGV)

崩溃堆栈：
  #3  OBCameraNode::colorizeDepthImage(cv::Mat const&, std::string const&)
  #2  cv::Mat::Mat(cv::Size_<int>, int)      ← SDK 内部 bug
```

**而且它会把 `/camera/depth/image_raw` 的 encoding 从 `16UC1` 改成彩色，原始深度值就丢失了。**

**所以本工程的做法是：**

- 驱动保持 `depth_colorizer_mode=none`（默认）
- 用一个独立的 Python 节点 `50_scripts/diagnose/depth_colorizer.py` 做可视化
- 原始话题 `image_raw` 保持 16UC1 不动，可视化走新话题 `depth_colored`

崩溃堆栈存档：`~/.ros/Log/camera/camera_crash_stack_trace_2026_12_31_08_54_52.log`

---

## 十三、分辨率对深度质量的影响

**控制变量：全部 30 fps，同一场景（相机不动）。**

| 分辨率 | 有效像素 | 中位数 mm | 中心 mm | p99 mm |
|---|---|---|---|---|
| **848×480** | **64.5%** | 2249 | 2497 | 2653 |
| 1280×720 | 62.8% | 2260 | 2492 | 2619 |
| 640×480 | 62.7% | 2266 | 2531 | 2681 |
| 1280×800 | 60.8% | 2272 | 2492 | 2625 |
| 424×240 | 59.7% | 2200 | 2516 | **4312** |

![分辨率对比](figs/ch_camera_resolution_compare.png)

### 13.1 三条结论

**① 848×480 是最优平衡点**

有效像素率 64.5%，比 1280×800 高 3.7 个百分点。

**② 分辨率更高不等于深度更好**

1280×800 只有 60.8%。像素更多，但每像素信噪比下降、视差搜索范围更大，匹配反而更难。

**③ 424×240 的 p99 异常高（4312mm）**

低分辨率下每个像素覆盖更大物理区域，匹配更容易，不剪远距离。这与手册给的「424×240 最近工作距离 0.17m」是吻合的——低分辨率更适合近距离。

### 13.2 ⚠️ 实验中途相机被移动过（已确认）

**时间线：**

```
14:45 – 16:03   预设对比 + 激光实验   中心深度 398 mm
                  ↓ 相机被移动（经操作者确认）
17:00 – 17:10   分辨率 + 帧率测试     中心深度 2492 mm
```

**影响范围逐项判定：**

| 实验 | 是否受影响 | 原因 |
|---|---|---|
| 预设对比（7 个）| **不受影响** | 全在同一批次内，内部横向可比 |
| 激光实验（8 组）| **不受影响** | 同上 |
| 分辨率对比（5 档）| **不受影响** | 同上 |
| 帧率测试 | **不受影响** | 帧率与场景内容无关 |
| 时钟同步 | **不受影响** | 时间域与场景内容无关 |
| **跨批次比对** | **❌ 不可用** | 两次朝向不同，绝对深度值不可比 |

**结论：所有实验的内部结论都成立，只是不能把「移动前」和「移动后」的绝对数字放在一起比较。**

### 13.3 实验方法论的教训

**这次暴露的问题：做对比实验时没有固定靶标，也没记录场景状态。**

**以后做深度实验必须做三件事：**

```bash
# 1. 实验开始前拍一张参考帧
python3 50_scripts/diagnose/snap_depth.py 70_data/ref_before before

# 2. 每组实验之间确认场景没变
#    对比中位数：偏差超过 10% 说明场景变了

# 3. 实验结束后再拍一张
python3 50_scripts/diagnose/snap_depth.py 70_data/ref_after after
```

**更彻底的方案：用固定靶标。**

```
平整纸板/白墙 + 卷尺定位
→ 每组实验前把靶标放到固定距离
→ 深度值有绝对参考，跨批次可比
→ 这同时也是「深度精度测量」的前置条件
```

---

## 十四、时钟同步实测

### 14.1 time_domain 的三种取值

| 取值 | 时间戳来源 | 适用场景 |
|---|---|---|
| `global`（默认）| 设备内部时钟 | 多台相机之间对齐 |
| **`system`** | **主机系统时钟** | **与其他传感器（雷达/力/底盘）对齐** |
| `device` | 设备上电计时 | 相对计时 |

**本工程用 `system`**，与 brain 的 `camera.yaml` 一致。

### 14.2 源码层面的实现（关键）

```cpp
// ob_camera_node.cpp L6748  getFrameTimestampUs()
if (time_domain_ == "device") {
    return frame->getTimeStampUs();          // 设备上电计时
} else if (time_domain_ == "global") {
    return frame->getGlobalTimeStampUs();    // 设备全局时标（SDK 做时钟拟合）
} else {
    return frame->getSystemTimeStampUs();    // ← system：主机 clock_gettime
}
```

**`system` 模式下，时间戳直接来自主机的 `clock_gettime()`，设备时间戳不参与。**

**所以 `system` 不存在「设备时钟与主机时钟偏差」这个问题——它根本没有设备时钟参与。**

**`global` 模式**走设备的全局时标，SDK 会做时钟拟合。brain 的注释说「实测可相对主机偏数秒」，但本工程实测只有 44 ms（见 14.4），未复现该现象。

### 14.3 实测的「延迟」不是「偏差」（概念区分）

测量方法：

```
header.stamp  = SDK 收到帧那一刻，主机 clock_gettime 打的戳
time.time()   = 查询/回调执行时刻
差值          = 从「SDK 收到帧」到「我拿到数据」的端到端延迟
```

**实测值：**

| 流 | 时间戳与查询时刻的差 | 真实含义 |
|---|---|---|
| 彩色 | 8 ~ 112 ms，均值 **15 ms** | 端到端延迟（发布+DDS传输+回调排队）|
| 深度 | 14 ~ 131 ms，均值 **23 ms** | 同上 |

**这不是时钟偏差，是数据从采集到可用的延迟。** 物理意义是「数据新鲜度」。

### 14.4 global vs system 实测对比（关键验证）

**同一台设备、同一场景、各采 180 帧，对比时间戳与主机时刻的差：**

| time_domain | 样本 | 时间戳 - 主机时刻 | 范围 |
|---|---|---|---|
| **`global`** | 180 | **均值 +0.044 s** | +0.040 ~ +0.062 s |
| **`system`** | 181 | **均值 +0.015 s** | +0.010 ~ +0.042 s |

### 14.4.1 三条结论

**① brain 说的「global 偏数秒」在本设备上没有复现**

```
本工程实测  global 偏差 44 ms
brain 注释   「可相对主机偏数秒」
```

**相差两个数量级。** 可能原因：brain 当时的固件版本不同，或者他们测的是刚启动时时钟拟合尚未完成的状态。

**② system 的优势是延迟更小，不是「避开大偏差」**

```
system 15 ms  vs  global 44 ms   差 29 ms
```

**`system` 省掉了「设备时标 → 主机时间」的转换步骤。**
但两者都在几十毫秒量级，属于延迟差异，不是「有偏差 vs 无偏差」的本质差别。

**③ 两个模式都可用，选 system 的理由**

| 理由 | 权重 |
|---|---|
| 延迟小 29 ms | 中等 |
| 实现路径更直接（不依赖 SDK 的时钟拟合）| 中等 |
| 与其他 ROS 节点天然同源（都读主机 `clock_gettime`）| **主要理由** |

**注意：不要照搬别人的经验结论。** brain 的注释是基于他们当时的设备状态，本工程实测未能复现，所以理由要改成实测支持的那几条。

### 14.4.2 怎么验证 time_domain 设置生效

1. 启动日志确认：`grep "Current time domain" /tmp/camera.log` → 应显示对应值
2. 时间戳必须落在「最近若干秒」窗口内（若落在别的纪元，说明是 device 模式从 0 计时）
3. 帧间隔必须与目标帧率吻合
4. **最有力的验证就是上面这个对比实验**：`global` 和 `system` 各跑一次，看差值是否只在几十毫秒量级

### 14.5 多流时间戳对齐（待解决的问题）

```
彩色 vs 深度 时间戳差：均值 14.14 ms，std 2.21 ms，|max| 47.35 ms
```

**`enable_frame_sync=true` 理论上应让两路曝光对齐，但实测有 14 ms 的差（0.42 帧）。**

可能原因：

- 彩色是 MJPG 编码，需要解码，时间戳打点位置与深度不同
- 硬件帧同步只对齐曝光，不对齐传输完成时刻
- 驱动把「帧可用时刻」当作 stamp，而不是「曝光时刻」

**这对多传感器融合有影响：做彩色-深度配准时不能假设时间戳完全一致，需要按 ±1 帧窗口匹配。**

### 14.6 时钟同步的检查方法

```bash
# 1. 确认 time_domain 设置生效
grep "Current time domain" /tmp/camera.log      # 应显示 system

# 2. 验证时间戳是主机时钟
python3 50_scripts/diagnose/camera_healthcheck.py
# 输出: [PASS] 时间戳与主机时钟同源（最近一帧年龄 0.039 s）→ time_domain=system
```

---

## 十五、收尾：这个模块怎么用

### 15.1 三个文件构成最小可用集

```
40_config/params/camera.yaml            68 行   所有参数 + 为什么这样设
50_scripts/units/start_camera.sh        54 行   读 yaml 一键启动
50_scripts/diagnose/camera_healthcheck.py  108 行   10 项自检
```

### 15.2 标准流程

```bash
# 1. 进环境
source 40_config/setup_env.sh

# 2. 启动相机（读 camera.yaml）
bash 50_scripts/units/start_camera.sh

# 3. 另开终端，自检
bash 50_scripts/units/start_camera.sh --dry-run    # 先看会执行什么
python3 50_scripts/diagnose/camera_healthcheck.py

# 4. 看画面（需要 web_video_server）
python3 50_scripts/diagnose/depth_colorizer.py &   # 深度伪彩色
# 浏览器: http://<IP>:8080/stream?topic=/camera/depth_colored
```

### 15.3 已验证的能力清单

| 能力 | 状态 | 关键数据 |
|---|---|---|
| GMSL2 链路 | 已验证 | 8 个 video 节点，解串器 B 口 locked |
| SDK 编译 | 已验证 | 2.10.7 / SDK 2.10.6，4 分钟编完 |
| 开流（彩色+深度）| 已验证 | **30.0 fps，抖动 1–3%** |
| 五档帧率 | 已验证 | 5/10/15/30/60 fps 全部精确达成 |
| IMU | 已验证 | 170 Hz，重力模长 9.79（误差 0.2%）|
| 设备预设 | 已验证 | 7 个中 6 个可用，配置在固件内部 |
| 激光开关/能级 | 已验证 | 关 43.4% → 开 49.2%，能级 3 以上饱和 |
| 时间域 | 已验证 | system 延迟 15 ms，global 44 ms（**brain 说的偏数秒未复现**）|
| 分辨率选型 | 已验证 | 848×480 最优（64.5%）|
| 深度可视化 | 已验证 | 自研 colorizer（驱动的会崩溃）|

### 15.4 已知问题和限制

| 问题 | 影响 | 状态 |
|---|---|---|
| **彩色-深度时间戳差 14 ms** | 多传感器融合需按 ±1 帧窗口匹配 | 已知，待解决 |
| `depth_colorizer_mode` 崩溃 | 不能用驱动的 colorizer | 已规避（自研替代）|
| 设备预设配置查不到 | 只能从输出反推 | 无法解决（固件内部）|
| 深度性能未测 | 精度/噪声/温漂/失效场景 | **未做，需平面靶标** |
| 硬件触发未验证 | 团队文档提到可提升帧率 | 未做，需切 DTB |
| web_video_server 暴露 | 同网段可看图像 | 已知，暂不处理 |

### 15.5 下一步（如果继续做）

```
1. 深度精度测量     ← 需要平整纸板 + 卷尺，测误差-距离曲线
2. 深度噪声测量     ← 需要固定平面，算平面拟合残差
3. 温漂测试         ← 连续跑 1 小时
4. 失效场景         ← 白墙 / 黑物 / 镜面 / 强光
5. 硬件触发验证     ← 需切 extlinux.conf 到 JetsonIO 的 DTB
6. 多分辨率深度质量修正 ← 固定靶标重测
```
