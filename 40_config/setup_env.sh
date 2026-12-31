#!/usr/bin/env bash
# 统一环境入口。建议在 ~/.bashrc 末尾加: source <工程根>/40_config/setup_env.sh
# 注意：本文件被 source，不要用 set -e。

# --- 工作空间根 ---
export R1207_WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# --- 本机专属配置(IP/网卡/标定)；统一默认值在 40_config/params/ ---
_HOST_ENV="$R1207_WS/40_config/host.env"
if [ -f "$_HOST_ENV" ]; then
  # shellcheck disable=SC1090
  source "$_HOST_ENV"
else
  echo "[env] 提示: 未找到本机配置 $_HOST_ENV（请新建并填写 IP/网卡）"
fi
unset _HOST_ENV

# --- Python 依赖隔离：使用系统 / ROS / 工作空间包，禁用用户 site-packages ---
export PYTHONNOUSERSITE=1

# --- ROS ---
export ROS_DISTRO="${ROS_DISTRO:-humble}"
[ -f "/opt/ros/${ROS_DISTRO}/setup.bash" ] && source "/opt/ros/${ROS_DISTRO}/setup.bash"

# --- colcon 工作空间 overlay ---
[ -f "$R1207_WS/30_ros_ws/install/setup.bash" ] && source "$R1207_WS/30_ros_ws/install/setup.bash"

# --- 本机实机域（在 host.env 里用 R1207_REAL_ROS_DOMAIN_ID 覆盖）---
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-${R1207_REAL_ROS_DOMAIN_ID:-10}}"

# --- 设备 SDK 库路径（按需取消注释）---
# export LD_LIBRARY_PATH="$R1207_WS/20_sdk/lidar_mid360/lib:$LD_LIBRARY_PATH"

# --- 故障诊断命令（只读；不使能、不清错）---
export PATH="$R1207_WS/50_scripts/diagnose:$PATH"

# echo "[env] 开发工作空间: $R1207_WS"
# echo "[env] 开发规范: $R1207_WS/AGENTS.md "
