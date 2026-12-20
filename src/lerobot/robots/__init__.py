# Modified for the Dobot E6 integration and private distribution.
from .config import RobotConfig
from .robot import Robot
from .utils import make_robot_from_config

ROBOT_CONFIGS = {}

# 1. 注册从臂配置类
try:
    from lerobot.robots.dobot_follower.config_dobot_follower import DobotFollowerConfig
    ROBOT_CONFIGS["dobot_follower"] = DobotFollowerConfig
except ImportError:
    pass

# 2. 从臂类按需延迟加载映射
def get_robot_class(robot_type: str):
    if robot_type == "dobot_follower":
        from lerobot.robots.dobot_follower.dobot_follower import DobotFollower
        return DobotFollower
    
    raise ValueError(f"未知的从臂机器人类型: '{robot_type}'")

__all__ = [
    "RobotConfig",
    "Robot",
    "make_robot_from_config",
    "ROBOT_CONFIGS",
    "get_robot_class",
]