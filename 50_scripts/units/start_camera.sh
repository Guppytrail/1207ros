#!/usr/bin/env bash
# 从 40_config/params/camera.yaml 读取参数并启动相机节点
#
# 用法:
#   bash 50_scripts/units/start_camera.sh             前台启动
#   bash 50_scripts/units/start_camera.sh --dry-run   只打印将要执行的命令
#   CAMERA_CONFIG=/path/to/other.yaml bash ...        换配置文件
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$(cd "$HERE/../.." && pwd)"
CFG="${CAMERA_CONFIG:-$WS/40_config/params/camera.yaml}"
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

if [ ! -f "$CFG" ]; then
  echo "[start_camera] 配置文件不存在: $CFG" >&2
  exit 1
fi

# 把 yaml 转成 key:=value 列表（跳过注释和空行）
ARGS=""
while IFS='' read -r line; do
  # 去掉行尾注释（但保留引号内的）
  stripped="${line%%#*}"
  # 跳过空行
  [ -z "$(echo "$stripped" | tr -d ' \t')" ] && continue
  # 取 key: value
  key=$(echo "$stripped" | cut -d: -f1 | tr -d ' \t')
  val=$(echo "$stripped" | cut -d: -f2- | sed 's/^ *//; s/ *$//')
  [ -z "$key" ] && continue
  # 值里有空格要加引号
  case "$val" in
    *" "*) ARGS="$ARGS $key:=\"$val\"" ;;
    *)     ARGS="$ARGS $key:=$val" ;;
  esac
done < "$CFG"

set +u
source "$WS/40_config/setup_env.sh" > /dev/null
set -u

CMD="ros2 launch orbbec_camera gemini_330_series.launch.py$ARGS"

echo "[start_camera] 配置:   $CFG"
echo "[start_camera] 域:     ROS_DOMAIN_ID=${ROS_DOMAIN_ID}"
echo "[start_camera] 命令:   $CMD"
echo ""

if [ "$DRY" = "1" ]; then
  echo "[start_camera] --dry-run，不执行"
  exit 0
fi

exec $CMD
