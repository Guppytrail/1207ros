#!/usr/bin/env bash
# 安装 systemd 单元：把 units/*.service 里的 @R1207_WS@ 渲染成实际路径后安装。
# 用法:
#   sudo bash 60_services/install_services.sh --dry-run   只渲染到临时目录，不安装
#   sudo bash 60_services/install_services.sh             安装并 enable
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$(cd "$HERE/.." && pwd)"
UNITS="$HERE/units"
DEST="/etc/systemd/system"
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

shopt -s nullglob
files=("$UNITS"/*.service "$UNITS"/*.timer)
if [ ${#files[@]} -eq 0 ]; then
  echo "[install] $UNITS 下没有 unit 文件，无事可做"
  exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
for f in "${files[@]}"; do
  sed "s|@R1207_WS@|$WS|g" "$f" > "$TMP/$(basename "$f")"
  echo "[render] $(basename "$f")"
done

if [ "$DRY" = "1" ]; then
  echo "[dry-run] 渲染结果在 $TMP，未安装"
  ls -1 "$TMP"
  exit 0
fi

install -m 0644 "$TMP"/* "$DEST"/
systemctl daemon-reload
for f in "${files[@]}"; do
  systemctl enable --now "$(basename "$f")"
done
echo "[install] 完成"
