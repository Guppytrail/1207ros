#!/usr/bin/env bash
# 用法:
#   bash 50_scripts/build_ws.sh                全部编译
#   bash 50_scripts/build_ws.sh --clean        清空 build/install/log 后重编
#   bash 50_scripts/build_ws.sh pkg_a pkg_b    只编指定包
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$HERE/../30_ros_ws"

if [ "${1:-}" = "--clean" ]; then
  rm -rf "$WS/build" "$WS/install" "$WS/log"
  shift || true
fi

set +u
source "$HERE/../40_config/setup_env.sh"
set -u

cd "$WS"
if [ "$#" -gt 0 ]; then
  colcon build --symlink-install --packages-select "$@"
else
  colcon build --symlink-install
fi
