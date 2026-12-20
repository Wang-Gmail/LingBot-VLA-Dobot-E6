# Configuration and checks · 配置与检查

## Environment · 环境

Use a separate Windows x64 environment and run from the repository root. The follower uses DirectShow and loads the included Dobot SDK relative to this checkout. Keep the editable install. With an existing isolated Python 3.10 environment, use `python -m pip install -r requirements.txt`. If the Orbbec wheel is unavailable, obtain the matching Windows Python SDK from the vendor and verify `import pyorbbecsdk` before integration testing.

本机离线检查使用 Python 3.10.20、Torch 2.7.1、Torchvision 0.22.1、NumPy 2.2.6、draccus 0.10.0、pyorbbecsdk2 2.0.18。依赖范围见 pyproject.toml 和 requirements.txt，未锁定所有间接依赖。不要覆盖现用训练环境。

## Preview only · 仅预览

Copy the template once, fill in the private copy locally and keep it out of Git. 初次创建本机配置，已有文件时跳过复制。

~~~powershell
if (!(Test-Path configs/e6.local.json)) { Copy-Item configs/e6.example.json configs/e6.local.json }
~~~

| Field | Meaning / 填写要求 |
| --- | --- |
| leader_ip, follower_ip | Distinct device IPv4 addresses. 推理仅需从臂，采集和遥操作需要主从臂。 |
| front_index, wrist_serial | OpenCV index and Orbbec serial. 按设备核实，腕部图像由独立进程获取。 |
| server_host, server_port, server_path | Bare hostname, TLS port and path. 主机名不含协议或端口，路径不放令牌。 |
| robot_config, task | Service configuration name and instruction. 与服务端配置及任务对应。 |

~~~powershell
python e6.py teleoperate
python e6.py record --grade b
python e6.py infer
~~~

These previews build arguments only. Empty fields cause a local error. Grade a, b or c maps to a Chinese instruction and a separate timestamped directory under dataset/sort_grade_*. Recording requests five episodes at 30 fps with Hub upload off. Treat local logs as private.

预览不会访问设备。真实执行需同时传入 `--execute` 并设置 `E6_ALLOW_HARDWARE` 为 `YES`。从臂连接代码包含清错、使能和运动调用。只有经授权的操作员按设备手册完成现场检查后才能启用。原始底层程序和厂商 SDK 另有入口，软件开关不能代替硬件安全措施。

**Hardware boundary.** The follower can clear faults, enable the robot and issue motion commands. Keep execution disabled pending supervised commissioning, verification of camera identity, calibration, joint units and order, tool I/O, motion limits, emergency stop and loss-of-connection behavior. The preview gate applies to e6.py. It is not a hardware interlock.

## Service contract · 服务接口

The client opens WSS, reads server metadata and sends a reset with the robot configuration name. Requests contain `observation.images.front`, `observation.images.left_wrist`, `observation.state` and `task`. Match the six joint fields in numerical order followed by `gripper`. The intended single-arm reply is a two-dimensional `action` array with seven columns. Verify shape, units, range and ordering against a simulated endpoint before connecting equipment.

服务端应由项目方提供。确认远端有权接收相机画面。测试中的 25 × 7 数组仅验证编码与解码，不验证模型质量、网络时延或动作安全。深度文件落盘取决于底层路径配置，请单独核查。

## Optional ACT baseline · 可选 ACT 基线

For a separate, prepared LeRobot-format dataset, replace the example path and repository ID. This CPU smoke run requests one step. It has not been run here. 以下命令仅用于本地 ACT 训练检查，请使用独立数据副本。

~~~powershell
python -m lerobot.scripts.train --dataset.root=./dataset/example --dataset.repo_id=local/example --policy.type=act --policy.device=cpu --policy.push_to_hub=false --steps=1 --output_dir=outputs/act-check
~~~
