"""Offline integration checks. No robot or WebSocket is opened."""
from test_preview import CFG, command, ROOT
import draccus
import numpy as np
from lerobot.record import RecordConfig
from lerobot.teleoperate import TeleoperateConfig
from lerobot_robot_client import LingBotVLARobotClientConfig
from msgpack_numpy import Packer, unpackb
from lerobot.robots.dobot_follower.dobot_follower import DobotFollower
from lerobot.teleoperators.dobot_leader.dobot_leader import DobotLeader
import os
os.environ.pop("E6_ALLOW_HARDWARE", None)
for mode, cls in [("infer", LingBotVLARobotClientConfig), ("record", RecordConfig), ("teleoperate", TeleoperateConfig)]:
    args = command(mode, CFG, "b")
    cfg = draccus.parse(cls, args=args[args.index("--robot.type=dobot_follower"):], exit_on_error=False)
    assert cfg.robot.follower_ip == CFG["follower_ip"]
    assert set(cfg.robot.cameras) == {"front", "left_wrist"}
    if mode != "infer":
        assert cfg.teleop.leader_ip == CFG["leader_ip"]
    print(mode, "parsed")
action = np.arange(175, dtype=np.float32).reshape(25, 7)
np.testing.assert_array_equal(unpackb(Packer().pack({"action": action}))["action"], action)
print("MessagePack round trip passed")
