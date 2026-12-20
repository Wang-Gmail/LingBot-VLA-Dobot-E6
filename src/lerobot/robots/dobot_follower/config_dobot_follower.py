# Modified for the Dobot E6 integration and private distribution.
from dataclasses import dataclass, field
from typing import Dict, Any

from lerobot.robots.config import RobotConfig

# ==========================================================
# OpenCV标准相机配置
# ==========================================================

try:
    from lerobot.cameras.opencv.config import OpenCVCameraConfig
except ImportError:
    try:
        from lerobot.cameras.config import CameraConfig as OpenCVCameraConfig
    except ImportError:
        OpenCVCameraConfig = None

# ==========================================================
# 通用相机包装（放行魔法方法与原生异常版）
# ==========================================================

class CameraDictWrapper:
    def __init__(self, d: Any):
        # 策略：预置基础属性，应对基类校验
        self.width = 640
        self.height = 480
        self.fps = 30
        self.color_mode = "rgb"
        self.type = "opencv"
        
        # 策略：尝试解包被命令行破坏的字符串
        if isinstance(d, str):
            try:
                import json
                d = json.loads(d.replace('\\"', '"').replace("'", '"'))
            except Exception:
                pass
        
        # 策略：清洗字典键名，剥离转义符
        if isinstance(d, dict):
            for k, v in d.items():
                clean_k = k.replace('\\"', '').replace('"', '').replace("'", "").strip()
                setattr(self, clean_k, v)

    def __getattr__(self, item):
        # 策略：恢复 Python 原生 hasattr 机制。找不到的属性必须抛出 AttributeError，严禁返回 None
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{item}'")

# ==========================================================
# Dobot Follower配置
# ==========================================================

@RobotConfig.register_subclass("dobot_follower")
@dataclass
class DobotFollowerConfig(RobotConfig):
    
    type: str = "dobot_follower"
    follower_ip: str = ""
    use_degrees: bool = True
    cameras: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        
        if isinstance(self.cameras, dict):
            new_cameras = {}
            for cam_name, cam_cfg in self.cameras.items():
                clean_name = cam_name.replace('\\"', '').replace('"', '').replace("'", "").strip()
                new_cameras[clean_name] = CameraDictWrapper(cam_cfg)
                
            self.cameras = new_cameras

        super().__post_init__()