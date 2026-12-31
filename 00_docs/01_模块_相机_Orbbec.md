# 模块：Orbbec Gemini 335Lg（GMSL2）

> 硬件：Orbbec Gemini 335Lg，GMSL2 接口
> 平台：Jetson Orin（ms-1826），内核 5.15.148-rt-ms
> 驱动：g300.ko 1.2.12 + obc_max96712.ko 1.2.06

---

## 一、快速上手（从零到枚举出设备）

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

**版本**：用 `v2.10.7`（2026-12-21 下载的分支快照）

**三条获取途径，按可靠性排序：**

| 方式 | 实测结果 |
|---|---|
| 网页下载 zip | **推荐**。截图见下 |
| `git clone` | **实测失败**：33 分钟下 114 MB 后报 `remote did not send all necessary objects` |
| 从别的机器拷 | 可用，但要确认来源没被改动过 |

**网页下载步骤**：

```
1. 打开 https://github.com/orbbec/OrbbecSDK_ROS2
2. 分支切到 v2-main
3. Code → Download ZIP
   得到 OrbbecSDK_ROS2-v2-main.zip（54 MB）
4. 解压得到 OrbbecSDK_ROS2-v2-main/（169 MB）
```

**为什么不用 git clone**：GitHub SSH 在国内约 73 KB/s，169 MB 要 40 分钟，且中途断线会导致 pack 不完整。zip 是一次性传输，失败可重试，不存在半成品。

### 2. 检查文件是否被安全软件加密

**这一步在 Windows 上准备的文件必须做，Linux 上下载的可以跳过。**

```bash
# 取三个不同类型的文件检查
file orbbec_camera/SDK/x64/lib/libOrbbecSDK.so.2.10.6   # 应为 ELF ... shared object
file orbbec_camera/SDK/include/libobsensor/ObSensor.h   # 应为 C source, ASCII text
file orbbec_camera/config/gemini330_series.yaml         # 应为 ASCII text
```

**判据**：

- `ASCII text` / `ELF` → 正常
- `data` 或乱码 → **被加密了，不能用**

再把头文件前几行打出来，能看到 `// Copyright (c) Orbbec Inc.` 就说明是明文。

### 3. 放入工程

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

### 4. 编译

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

### 5. 验证设备（不开流）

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

### 6. 启动相机（开流）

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

**实测能力**：

```
color   MJPG   1280x800 / 1280x720 / 848x480 / 640x480   5-60 fps
depth   Z16    同上                                       5-30 fps
ir_l/r  GREY   同上
```

**关键点**：GMSL 相机不走 UVC。真正干活的是 `g300.ko`（Orbbec 厂商驱动）和 `obc_max96712.ko`（解串器驱动），不是内核的 `uvcvideo`。所以 `lsusb` 里看不到它。

**第二个解串器**：`9-006b` 是同一个包里的第二块 MAX96712，A/B/C/D 四口全程 unlocked，没接相机。

---

## 三、版本与来源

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

## 四、踩坑记录

### 坑 1：git clone 中途失败，114 MB 白下

```
现象：33 分钟后 error: remote did not send all necessary objects
原因：GitHub SSH 在国内约 73 KB/s，中途断线导致 pack 不完整
解决：改用网页下载 zip，一次性传输，失败可重试
```

### 坑 2：从 Windows 拷贝的软链会变成实体文件

```
现象：libOrbbecSDK.so 和 .so.2 各占 16 MB，总共多占 32 MB
原因：Windows 文件系统不保留 Linux 软链
解决：删掉副本，用 ln -sf 重建三层软链
```

### 坑 3：zip 解压在某些工具下同样破坏软链

```
同上。解压后必须 ls -la 检查是不是 lrwxrwxrwx
```

### 坑 4：Windows 上的文件可能被安全软件加密

```
现象：文件大小正常，但在 Linux 上 file 显示 "data"，ldd 报缺依赖
检查：file <文件名>  应显示 ASCII text 或 ELF
解决：优先在 Linux 上下载；必须用 Windows 文件时，传完立刻 file 验证
```

### 坑 5：`source xxx.sh | sed` 导致变量不生效

```
现象：source 完变量还是空的
原因：管道让 source 跑在子 shell 里，环境变量不会传回父 shell
解决：source 不要接管道。要过滤输出就先 source，再单独执行命令
```

### 坑 6：`set -u` 会让 ROS 的 setup.bash 报错退出

```
原因：ROS 的 setup 脚本引用了未定义变量，set -u 下直接中断
解决：source 环境脚本时不要用 set -u
```

### 坑 7：ICMP 不通不代表主机不在线

```
现象：ping 不通的机器，TCP 22 却是开放的
原因：防火墙挡 ICMP，但放行 TCP
解决：探测主机时用 TCP 端口扫描，不要只依赖 ping
```

---

## 五、怎么看图像（不需要接显示器）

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
export ROS_DOMAIN_ID=88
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
