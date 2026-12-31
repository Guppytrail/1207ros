#!/usr/bin/env bash
# 把实机板上生成的图同步到开发机（图必须进 git，否则文档里是死链接）
#
# 用法（在 Windows 的 cmd 里执行）：
#   plink -ssh -batch -hostkey <fp> -pw admin user@<板子IP> "tar czf - -C /path/1207ros/00_docs figs" ^
#     | plink -ssh -batch -pw ubuntu ubuntu@<VM_IP> "tar xzf - -C /home/ubuntu/1207ros/00_docs"
#
# 或者在本机执行：bash sync_figs_to_dev.sh
