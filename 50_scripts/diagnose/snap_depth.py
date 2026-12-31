#!/usr/bin/env python3
"""抓一帧深度图，保存：
   - <label>_depth16.png     16 位原始（无损，用于数据）
   - <label>_depth_jet.png   jet 伪彩色 + 直方图均衡（用于人眼看）
   - <label>_depth_gray.png  灰度归一化
   - <label>_stat.json       统计

⭐ 为什么自己做伪彩色？
   驱动自带的 depth_colorizer_mode 在 SDK 2.10.6 上会段错误崩溃（已验证），
   而且它会把 depth/image_raw 从 16UC1 改成彩色，丢失原始深度数据。
   自己做的好处：原始数据保留，可视化另存。
"""
import sys, os, json, time
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from PIL import Image as PILImage

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
LABEL = sys.argv[2] if len(sys.argv) > 2 else "frame"

class Snapper(Node):
    def __init__(self):
        super().__init__('snap_depth')
        self.msg = None
        self.create_subscription(Image, '/camera/depth/image_raw', self.cb, 10)
    def cb(self, m):
        if self.msg is None:
            self.msg = m

def jet_colorize(depth_mm, vmin=0, vmax=None):
    """深度图 -> jet 伪彩色（BGR->RGB 调整）"""
    arr = depth_mm.astype(np.float32)
    valid = arr[arr > 0]
    if vmax is None:
        vmax = float(np.percentile(valid, 99)) if valid.size else 5000.0
    vmax = max(vmax, vmin + 1)
    norm = np.clip((arr - vmin) / (vmax - vmin), 0, 1)
    # jet 近似：R 从 0->255 再回落，G 中段高，B 前段高
    r = np.clip(1.5 - np.abs(4*norm - 3), 0, 1)
    g = np.clip(1.5 - np.abs(4*norm - 2), 0, 1)
    b = np.clip(1.5 - np.abs(4*norm - 1), 0, 1)
    rgb = (np.stack([r, g, b], axis=-1) * 255).astype(np.uint8)
    rgb[depth_mm == 0] = 0   # 无效区纯黑
    return rgb, vmax

def main():
    os.makedirs(OUT, exist_ok=True)
    rclpy.init()
    n = Snapper()
    t0 = time.time()
    while time.time() - t0 < 15 and n.msg is None:
        rclpy.spin_once(n, timeout_sec=0.1)

    if n.msg is None:
        print(json.dumps({'ok': False, 'error': 'no frame'}))
        rclpy.shutdown(); return 1

    m = n.msg
    arr = np.frombuffer(bytes(m.data), dtype=np.uint16).reshape(m.height, m.width)

    p16 = os.path.join(OUT, '%s_depth16.png' % LABEL)
    PILImage.fromarray(arr).save(p16)

    rgb, vmax = jet_colorize(arr)
    pjet = os.path.join(OUT, '%s_depth_jet.png' % LABEL)
    PILImage.fromarray(rgb).save(pjet)

    valid = arr[arr > 0]
    if valid.size:
        vis = np.clip(arr.astype(np.float32) / vmax * 255.0, 0, 255).astype(np.uint8)
    else:
        vis = np.zeros_like(arr, dtype=np.uint8)
    pgray = os.path.join(OUT, '%s_depth_gray.png' % LABEL)
    PILImage.fromarray(vis).save(pgray)

    total = int(arr.size)
    stat = {
        'ok': True, 'label': LABEL,
        'width': int(m.width), 'height': int(m.height), 'encoding': m.encoding,
        'frame_id': m.header.frame_id,
        'stamp': '%d.%09d' % (m.header.stamp.sec, m.header.stamp.nanosec),
        'file16': p16, 'file_jet': pjet, 'file_gray': pgray,
        'jet_vmax_mm': round(vmax, 1),
        'total_px': total, 'valid_px': int(valid.size),
        'valid_ratio': round(float(valid.size)/total, 4),
        'min_mm': int(valid.min()) if valid.size else 0,
        'max_mm': int(valid.max()) if valid.size else 0,
        'mean_mm': round(float(valid.mean()), 1) if valid.size else 0.0,
        'median_mm': int(np.median(valid)) if valid.size else 0,
        'p1_mm': int(np.percentile(valid,1)) if valid.size else 0,
        'p99_mm': int(np.percentile(valid,99)) if valid.size else 0,
        'std_mm': round(float(valid.std()), 1) if valid.size else 0.0,
        'center_mm': int(arr[m.height//2, m.width//2]),
        'center_3x3_mm': int(np.median(arr[m.height//2-1:m.height//2+2, m.width//2-1:m.width//2+2])),
    }
    with open(os.path.join(OUT, '%s_stat.json' % LABEL), 'w') as f:
        json.dump(stat, f, indent=2, ensure_ascii=False)
    print(json.dumps(stat, ensure_ascii=False))
    n.destroy_node(); rclpy.shutdown(); return 0

if __name__ == '__main__':
    sys.exit(main())
