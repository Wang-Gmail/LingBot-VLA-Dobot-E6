# Modified for the Dobot E6 integration and private distribution.
from .config import TeleoperatorConfig
from .teleoperator import Teleoperator
from .utils import make_teleoperator_from_config

# -------------------------------------------------------------------------
# 主臂配置类注册表 (加到此字典中的 type 才能被 CLI 参数识别)
# -------------------------------------------------------------------------
TELEOPERATOR_CONFIGS = {}

try:
    from lerobot.teleoperators.dobot_leader.config_dobot_leader import DobotLeaderConfig
    TELEOPERATOR_CONFIGS["dobot_leader"] = DobotLeaderConfig
except ImportError:
    pass

# -------------------------------------------------------------------------
# 主臂实体类按需延迟加载映射
# -------------------------------------------------------------------------
def get_teleop_class(teleop_type: str):
    """根据 teleop_type 动态返回对应的主臂 Teleoperator 类"""
    if teleop_type == "dobot_leader":
        from lerobot.teleoperators.dobot_leader.dobot_leader import DobotLeader
        return DobotLeader
    
    raise ValueError(f"未知的主臂遥控器类型: '{teleop_type}'。请检查 teleoperators/__init__.py 中的注册映射。")

# 导出 LeRobot 框架所需的全部基类和配置
__all__ = [
    "TeleoperatorConfig",
    "Teleoperator",
    "make_teleoperator_from_config",
    "TELEOPERATOR_CONFIGS",
    "get_teleop_class",
]