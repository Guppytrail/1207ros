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

### 2.2 能力

**实测能力**：

```
color   MJPG   1280x800 / 1280x720 / 848x480 / 640x480   5-60 fps
depth   Z16    同上                                       5-30 fps
ir_l/r  GREY   同上
```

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

## 六、版本与来源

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

## 七、怎么看图像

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
