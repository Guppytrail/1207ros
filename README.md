# 1207ros

编号 **1207** 的个人工程研究与传感器测试平台。

## 定位

| 项 | 说明 |
|---|---|
| 性质 | 个人研究工程 |
| 硬件 | Jetson 算力板（真实硬件接口） |
| 形态 | 不预设完整机器人；接入设备与测试内容由使用者决定 |
| 当前设备 | Orbbec Gemini 335Lg（GMSL2） |
| 用途 | 工程研究、传感器测试、参数与边界验证 |

## 目录结构

| 目录 | 用途 | 进 Git |
|---|---|---|
| `00_docs/` | 规范、实测记录、结论 | 是 |
| `10_system/` | 系统级依赖安装脚本（apt / ROS 包） | 是 |
| `20_sdk/` | 厂商 SDK（源码 + 归档） | 是（>100MB 除外）|
| `30_ros_ws/` | 唯一 colcon 工作区，仅 `src/` 进 Git | `src/` |
| `40_config/` | `host.env` + `setup_env.sh` + `params/` + `machines/` | 是 |
| `50_scripts/` | 启动 / 健康检查 / 运维入口 | 是 |
| `60_services/` | systemd 模板（`@R1207_WS@` 占位） | 是 |
| `70_data/` | 日志 / 录包 / 测试产物 | 否 |

> 数字前缀 = 依赖顺序：系统 → SDK → ROS → 配置 → 脚本 → 服务 → 数据。

## 快速开始

```bash
cd <工程根>
source 40_config/setup_env.sh
bash 50_scripts/healthcheck/healthcheck.sh
git status -sb
```

## 环境

| 项 | 值 |
|---|---|
| ROS | Humble |
| ROS_DOMAIN_ID | 由 `40_config/host.env` 的 `R1207_REAL_ROS_DOMAIN_ID` 决定 |

开发规范见 [AGENTS.md](AGENTS.md)。

## 文档

| 文档 | 内容 |
|---|---|
| [00_docs/README.md](00_docs/README.md) | 文档索引 |
| [00_docs/01_模块_相机_Orbbec.md](00_docs/01_模块_相机_Orbbec.md) | 相机模块：快速上手 + 硬件链路 + 踩坑记录 |
| [00_docs/02_环境与约定.md](00_docs/02_环境与约定.md) | 两台机器的环境、目录约定、工作流 |
| [00_docs/03_部署与同步.md](00_docs/03_部署与同步.md) | 实机板 ↔ 开发机的同步流程 |
