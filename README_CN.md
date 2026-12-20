# LingBot-VLA · Dobot E6 机械臂智能控制系统

[English](README.md) · [配置与检查](docs/OPERATIONS.md) · [代码来源](docs/SOURCES.md)

项目以果品分级为例，展示如何用 LeRobot 采集机械臂示范，再由本地客户端向外部 LingBot-VLA 服务请求动作。采集时，操作员通过主臂带动从臂。推理时，客户端把两个视角的彩色图像、机械臂状态和任务指令发给服务端，在本地排队执行返回的动作。

<p align="center"><img src="assets/sorting.gif" width="300" alt="Dobot E6 在果品分级实验台上移动果品"></p>

画面截自项目原有的加速实拍视频，仅展示实验台和分拣过程。视频无法单独证明控制策略或任务成功率。

## 系统架构

~~~mermaid
flowchart LR
    L[主臂] -->|遥操作| F[E6 从臂]
    C[前视 RGB 与腕部 RGB-D] --> O[LeRobot 观测]
    F -->|六关节与末端状态| O
    O --> D[(本地示范数据)]
    D -.-> A[可选 ACT 基线训练]
    O -->|双路 RGB 与状态| P[推理客户端]
    T[语言指令] --> P
    P -->|WSS / MessagePack| S[外部 LingBot-VLA 服务]
    S -->|动作块| Q[本地队列与平滑]
    Q --> F
~~~

腕部相机可以采集深度。本版客户端构建推理请求时跳过嵌套的深度特征。每块 25 个动作、控制目标 15 Hz 均为配置值，实际频率需要现场测量。

## 从离线检查开始

在仓库根目录运行。第一条测试只依赖 Python 标准库，后续命令使用独立环境。

~~~powershell
python tests/test_preview.py
conda env create -f environment.yml
conda activate e6-review
python tests/integration.py
~~~

| 想查看的功能 | 入口 |
| --- | --- |
| 预览遥操作、采集和推理参数 | [统一入口](e6.py) |
| 主从臂和相机适配 | [主臂](src/lerobot/teleoperators/dobot_leader/dobot_leader.py) · [从臂与腕部相机](src/lerobot/robots/dobot_follower/dobot_follower.py) |
| 观测映射、动作队列和实时分块 | [推理客户端](lerobot_example/scripts/lerobot_robot_client.py) |
| 本地策略训练 | [LeRobot 训练入口](src/lerobot/scripts/train.py) |

三种模式的参数解析和模拟动作序列化均可离线检查。请先阅读[配置与检查](docs/OPERATIONS.md)。本版未做全新环境安装、在线服务联调或真机验证。

仓库不含训练数据、权重、标定文件、服务端程序或真实设备配置。原有训练示例使用 ACT。要训练或微调 LingBot-VLA，还需要对应的外部训练工程。
