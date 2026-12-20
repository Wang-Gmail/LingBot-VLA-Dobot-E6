# LingBot-VLA · Dobot Magician E6

[简体中文](README_CN.md) · [Configuration and checks](docs/OPERATIONS.md) · [Source notes](docs/SOURCES.md)

This project connects a Dobot E6 sorting station to LeRobot. An operator records demonstrations with a leader arm. During inference, the follower sends two RGB views, its state and a task description to an external LingBot-VLA service. A local queue schedules the returned actions.

<p align="center"><img src="assets/sorting.gif" width="300" alt="Dobot arm moving fruit on a grading bench"></p>

*Accelerated excerpt from the original sorting video. The clip illustrates the setup. It does not establish which policy controlled the arm or measure success rate.*

## Data flow

~~~mermaid
flowchart LR
    L[Leader E6] -->|Teleoperation| F[Follower E6]
    C[Front RGB + wrist RGB-D] --> O[LeRobot observations]
    F -->|Six joints + gripper| O
    O --> D[(Local recordings)]
    D -.-> A[Optional ACT baseline]
    O -->|RGB pair + state| P[WebSocket client]
    T[Task text] --> P
    P -->|WSS / MessagePack| S[External LingBot-VLA]
    S -->|Action chunks| Q[Local queue + smoothing]
    Q --> F
~~~

The example requests 25 actions per chunk at a 15 Hz control target. The client omits the nested depth feature when building the network payload. These settings are configuration values. Actual throughput depends on the hardware and server.

## Start offline

Run from the checkout root with Python 3.10. The first test uses only the standard library.

~~~powershell
python tests/test_preview.py
conda env create -f environment.yml
conda activate e6-review
python tests/integration.py
~~~

The integration check parses three command lines and exercises serialization with synthetic data. It opens no robot connection. See the [operations guide](docs/OPERATIONS.md) before using equipment.

| Work area | Entry point |
| --- | --- |
| Preview capture, teleoperation or inference | [e6.py](e6.py) |
| Follower and wrist camera worker | [Dobot follower](src/lerobot/robots/dobot_follower/dobot_follower.py) |
| Demonstration input | [Dobot leader](src/lerobot/teleoperators/dobot_leader/dobot_leader.py) |
| Observation mapping and action scheduling | [Inference client](lerobot_example/scripts/lerobot_robot_client.py) |
| Local policy training | [LeRobot trainer](src/lerobot/scripts/train.py) |

This private source snapshot excludes datasets, checkpoints, calibration, server software and machine-specific configuration. The local ACT example is separate from LingBot-VLA training. The original video predates this checkout. Live motion, server compatibility and a clean installation remain unverified.
