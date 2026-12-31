# AGENTS.md - 1207ros 开发入口

> Codex、Claude Code、Cursor、Gemini 等开发助手进入仓库后应先阅读本文件。

## 工程性质

本工程是硬件测试与研究平台，不预设完整机器人形态。
实际接入的设备、启用的模块以使用者的实际配置为准，不要按整机假设去补全目录或服务。

## 第一原则

所有项目代码、配置、脚本、文档和可复现工具只放在本工程根目录，并按既有目录职责归档。
运行日志和采集数据统一进入 `70_data/`。

## 开发前

```bash
cd <工程根>
source 40_config/setup_env.sh
bash 50_scripts/healthcheck/healthcheck.sh
git status -sb
```

工作区可能存在其他进程正在写入的修改。只改任务相关文件，不覆盖、回退或顺手整理他人的改动。

## 目录边界

- `00_docs/`：规范、实测记录、结论。
- `10_system/`：系统级依赖安装脚本（apt / ROS 包）。
- `20_sdk/`：厂商原始 SDK、动态库、头文件、资源与授权接口。业务代码不得放入这里。
- `30_ros_ws/`：唯一 colcon 工作空间；只维护 `src/`，不手改 `build/install/log`。
- `30_ros_ws/src/drivers/`：硬件和厂商 SDK 的 ROS 2 适配层。
- `30_ros_ws/src/vision/`、`sim/`、`control/`：分别放视觉、仿真和控制代码。
- `40_config/`：整机共享配置，为 `host.env` 和 `setup_env.sh`；参数放 `params/`。
- 模块专属 YAML、示例环境文件放在模块自己的 `config/`；模块工具放在自己的 `tools/`。
- `50_scripts/`：跨组件启动、健康检查和整机运维入口。
- `60_services/`：systemd 模板；仓库路径必须使用 `@R1207_WS@`。
- `70_data/`：日志、会话、指标、录包和测试产物，不进 Git。

## 硬性规则

1. 不新建第二个 colcon 工作空间。
2. 相机启动保持 `uvc_backend:=v4l2`；所有终端使用一致的 `ROS_DOMAIN_ID`。
3. 厂商 SDK 与我们的 ROS 驱动、业务代码保持单向依赖，禁止反向引用。
4. 新服务使用 `60_services/install_services.sh` 安装；改服务模板后重新安装并重启。
5. 修改后运行与风险相称的测试、构建和真机检查。
6. 提交前执行 `git diff --check`，确认密钥、日志、构建产物没有进入暂存区。
7. 提交时只暂存本任务文件。
