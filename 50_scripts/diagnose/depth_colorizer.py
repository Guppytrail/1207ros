#!/usr/bin/env python3
"""把 16 位深度话题实时转成 BGR8 伪彩色，发布到新话题，供 web_video_server 显示。

订阅  /camera/depth/image_raw     sensor_msgs/Image  16UC1（毫米）
发布  /camera/depth_colored       sensor_msgs/Image  bgr8

⭐ 为什么不直接用驱动的 depth_colorizer_mode？
   已验证：SDK 2.10.6 上该功能会段错误崩溃（colorizeDepthImage 里 cv::Mat 构造）。
   而且它会把原话题的 encoding 从 16UC1 改成彩色，丢掉原始深度值。
   本节点不碰原话题，只额外发布一路可视化用的话题。

用法：
    export ROS_DOMAIN_ID=199
    python3 depth_colorizer.py
"""
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
import cv2

class DepthColorizer(Node):
    def __init__(self):
        super().__init__('r1207_depth_colorizer')
        self.declare_parameter('vmax_percentile', 99.0)
        self.declare_parameter('vmax_mm', 0.0)   # 0 = 用分位数自适应
        self.sub = self.create_subscription(
            Image, '/camera/depth/image_raw', self.cb, 10)
        self.pub = self.create_publisher(
            Image, '/camera/depth_colored', 10)
        self.vmax = 5000.0
        self.n = 0
        self.get_logger().info('depth colorizer started: /camera/depth/image_raw -> /camera/depth_colored')

    def cb(self, msg):
        arr = np.frombuffer(bytes(msg.data), dtype=np.uint16).reshape(msg.height, msg.width)
        valid = arr[arr > 0]

        fixed = float(self.get_parameter('vmax_mm').value)
        if fixed > 0:
            vmax = fixed
        elif valid.size > 0:
            pct = float(self.get_parameter('vmax_percentile').value)
            vmax = float(np.percentile(valid, pct))
        else:
            vmax = self.vmax
        vmax = max(vmax, 1.0)
        self.vmax = vmax

        norm = np.clip(arr.astype(np.float32) / vmax * 255.0, 0, 255).astype(np.uint8)
        colored = cv2.applyColorMap(norm, cv2.COLORMAP_JET)
        colored[arr == 0] = 0        # 无效区域纯黑

        out = Image()
        out.header = msg.header
        out.height = msg.height
        out.width = msg.width
        out.encoding = 'bgr8'
        out.is_bigendian = 0
        out.step = msg.width * 3
        out.data = colored.tobytes()
        self.pub.publish(out)

        self.n += 1
        if self.n % 100 == 0:
            self.get_logger().info(
                'published %d frames, vmax=%.0f mm, valid=%.1f%%'
                % (self.n, vmax, valid.size / arr.size * 100))

def main():
    rclpy.init()
    n = DepthColorizer()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
    finally:
        n.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
