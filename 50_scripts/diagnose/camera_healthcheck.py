#!/usr/bin/env python3
"""相机健康检查：硬件链路 / 话题 / 帧率 / 时间域。

只读，不启动相机。需要相机已经在跑。

用法：
    export ROS_DOMAIN_ID=199
    python3 camera_healthcheck.py
    python3 camera_healthcheck.py --fps-window 10    # 帧率观察窗口（秒）
"""
import sys, time, statistics, argparse
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, CameraInfo

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fps-window', type=float, default=6.0)
    args = ap.parse_args()

    p = 0; f = 0; w = 0
    def ok(m):  nonlocal p; p += 1; print("  [PASS] %s" % m)
    def no(m):  nonlocal f; f += 1; print("  [FAIL] %s" % m)
    def wn(m):  nonlocal w; w += 1; print("  [WARN] %s" % m)

    print("=========== 相机健康检查 ===========")

    # 1. 硬件链路（不需要 ROS）
    print("\n--- 1. 硬件链路 ---")
    import subprocess
    try:
        lsmod = subprocess.run(['lsmod'], capture_output=True, text=True).stdout
        for m in ('g300', 'obc_max96712'):
            ok("模块 %s 已加载" % m) if m in lsmod else no("模块 %s 未加载" % m)
    except Exception as e:
        wn("lsmod 失败: %s" % e)

    import glob
    devs = sorted(glob.glob('/dev/video*'))
    n_gmsl = len([d for d in devs if int(d.replace('/dev/video','')) >= 12])
    ok("GMSL video 节点 %d 个（期望 8）" % n_gmsl) if n_gmsl == 8 else no("GMSL video 节点 %d 个（期望 8）" % n_gmsl)

    # 2+3. 订阅并收帧（话题存在性用「能否收到帧」判断，比查图更可靠）
    rclpy.init()
    node = Node('camera_healthcheck')

    stamps = {'c': [], 'd': []}
    infos = {'c': 0, 'd': 0}
    node.create_subscription(Image, '/camera/color/image_raw',
                             lambda m: stamps['c'].append(m.header.stamp.sec + m.header.stamp.nanosec*1e-9), 10)
    node.create_subscription(Image, '/camera/depth/image_raw',
                             lambda m: stamps['d'].append(m.header.stamp.sec + m.header.stamp.nanosec*1e-9), 10)
    node.create_subscription(CameraInfo, '/camera/color/camera_info',
                             lambda m: infos.__setitem__('c', infos['c']+1), 10)
    node.create_subscription(CameraInfo, '/camera/depth/camera_info',
                             lambda m: infos.__setitem__('d', infos['d']+1), 10)

    print("\n--- 2. 话题收帧（观察 %.0f 秒）---" % args.fps_window)
    t0 = time.time()
    while time.time() - t0 < args.fps_window:
        rclpy.spin_once(node, timeout_sec=0.05)

    for k, topic in (('c', '/camera/color/image_raw'), ('d', '/camera/depth/image_raw')):
        ok("%s 收到 %d 帧" % (topic, len(stamps[k]))) if stamps[k] else no("%s 无帧" % topic)
    for k, topic in (('c', '/camera/color/camera_info'), ('d', '/camera/depth/camera_info')):
        ok("%s 收到 %d 条" % (topic, infos[k])) if infos[k] else no("%s 无数据" % topic)

    # 3. 帧率
    print("\n--- 3. 帧率 ---")

    for k, name in (('c','彩色'), ('d','深度')):
        ts = [t for t in stamps[k]]
        gaps = [ts[i+1]-ts[i] for i in range(len(ts)-1) if ts[i+1] > ts[i]]
        if len(gaps) < 5:
            no("%s 帧数不足（%d）" % (name, len(ts)))
            continue
        avg = statistics.mean(gaps)
        sd = statistics.pstdev(gaps)
        fps = 1.0/avg
        jitter_pct = sd/avg*100
        line = "%s: %.1f fps，帧间隔 %.1f±%.1f ms，抖动 %.1f%%" % (
            name, fps, avg*1000, sd*1000, jitter_pct)
        ok(line) if jitter_pct < 10 else wn(line)

    # 4. 时间域
    print("\n--- 4. 时间域 ---")
    try:
        ts = stamps['c']
        if ts:
            import datetime
            lag = time.time() - ts[-1]
            if abs(lag) < 1.0:
                ok("时间戳与主机同源（最近一帧年龄 %.3f s，这是延迟不是偏差）→ time_domain=system" % lag)
            else:
                wn("时间戳与主机差 %.3f s，超出正常延迟范围 → 可能是 global 或 device 时钟" % lag)
    except Exception as e:
        wn("时间域检查失败: %s" % e)

    node.destroy_node()
    rclpy.shutdown()

    print("\n=========== 结果: PASS=%d FAIL=%d WARN=%d ===========" % (p, f, w))
    print("  结论: %s" % ("可用" if f == 0 else "有 %d 项失败" % f))
    return 0 if f == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
