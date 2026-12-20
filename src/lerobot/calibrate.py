# Modified for the Dobot E6 integration and private distribution.
import logging
import sys
import os
from dataclasses import asdict, dataclass
from pprint import pformat

import draccus

# 1. 强力挂载：强制 Python 优先读取你本地修改过的源码目录
# (如果你的 src 或 lerobot 文件夹在其他地方，请相应修改这里的相对路径)
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))) 

from lerobot.cameras.opencv.configuration_opencv import OpenCVCameraConfig
from lerobot.cameras.realsense.configuration_realsense import RealSenseCameraConfig
from lerobot.robots import (
    Robot,
    RobotConfig,
    make_robot_from_config,
)
from lerobot.teleoperators import (
    Teleoperator,
    TeleoperatorConfig,
    make_teleoperator_from_config,
)
from lerobot.utils.utils import init_logging

# ==========================================
# 2. 关键导入：
# 直接强行导入你的配置类，这一步会瞬间激活 @RobotConfig.register_subclass 装饰器！
# ==========================================
try:
    from lerobot.robots.dobot_follower.config_dobot_follower import DobotFollowerConfig
    print("✅ 成功注册 DobotFollowerConfig！")
except ImportError as e:
    print(f"❌ 严重警告：找不到你的 dobot_follower 配置文件，请检查文件路径！详细报错: {e}")


@dataclass
class CalibrateConfig:
    teleop: TeleoperatorConfig | None = None
    robot: RobotConfig | None = None

    def __post_init__(self):
        if bool(self.teleop) == bool(self.robot):
            raise ValueError("Choose either a teleop or a robot.")
        self.device = self.robot if self.robot else self.teleop


@draccus.wrap()
def calibrate(cfg: CalibrateConfig):
    init_logging()
    logging.info(pformat(asdict(cfg)))

    if isinstance(cfg.device, RobotConfig):
        device = make_robot_from_config(cfg.device)
    elif isinstance(cfg.device, TeleoperatorConfig):
        device = make_teleoperator_from_config(cfg.device)

    device.connect(calibrate=False)
    device.calibrate()
    device.disconnect()


def main():
    calibrate()


if __name__ == "__main__":
    main()