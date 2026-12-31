#!/usr/bin/env bash
# 1207ros 健康检查：环境 / 结构 / ROS / git。只读，不启动任何节点。
# 用法：bash 50_scripts/healthcheck/healthcheck.sh

pass=0; fail=0; warn=0
ok()   { echo "  [PASS] $1"; pass=$((pass+1)); }
no()   { echo "  [FAIL] $1"; fail=$((fail+1)); }
warn_(){ echo "  [WARN] $1"; warn=$((warn+1)); }

echo "=========== 1207ros healthcheck ==========="
echo "  时间: $(date '+%Y-%m-%d %H:%M:%S')   主机: $(hostname)"
echo ""

echo "--- 1. 环境变量 ---"
[ -n "${R1207_WS:-}" ] && ok "R1207_WS=$R1207_WS" || warn_ "R1207_WS 未设置（先 source 40_config/setup_env.sh）"
WS="${R1207_WS:-$(cd "$(dirname "$0")/../.." && pwd)}"
echo "        ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-<未设置>}  ROS_DISTRO=${ROS_DISTRO:-<未设置>}"
[ "${PYTHONNOUSERSITE:-}" = "1" ] && ok "PYTHONNOUSERSITE=1" || warn_ "PYTHONNOUSERSITE 未设为 1"

echo ""
echo "--- 2. ROS ---"
command -v ros2 >/dev/null && ok "ros2 可用" || no "ros2 不可用"

echo ""
echo "--- 3. 顶层结构 ---"
for d in 00_docs 10_system 20_sdk 30_ros_ws 40_config 50_scripts 60_services 70_data; do
  [ -d "$WS/$d" ] && ok "$d/" || no "$d/ 缺失"
done

echo ""
echo "--- 4. 配置文件 ---"
for f in AGENTS.md README.md .gitignore 40_config/setup_env.sh 40_config/host.env; do
  [ -f "$WS/$f" ] && ok "$f" || no "$f 缺失"
done

echo ""
echo "--- 5. git ---"
if [ -d "$WS/.git" ]; then
  ok "git 仓库存在（分支 $(git -C "$WS" branch --show-current 2>/dev/null)）"
  n=$(git -C "$WS" status --porcelain 2>/dev/null | wc -l)
  [ "$n" -eq 0 ] && ok "工作区干净" || warn_ "$n 个未提交改动"
  git -C "$WS" remote get-url origin >/dev/null 2>&1 && ok "远程源已配置" || warn_ "未配置远程源"
else
  no "git 仓库缺失"
fi

echo ""
echo "=========== 结果: PASS=$pass FAIL=$fail WARN=$warn ==========="
[ "$fail" -eq 0 ] && echo "  结论: 可用" || echo "  结论: $fail 项失败"
exit 0
