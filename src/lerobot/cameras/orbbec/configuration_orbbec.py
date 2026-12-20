from dataclasses import dataclass

from lerobot.cameras import CameraConfig


@dataclass
class OrbbecCameraConfig(CameraConfig):

    type: str = "orbbec"

    index_or_path: str | None = None

    dataset_dir: str = "./dataset"

    camera_name: str = "left_wrist"

    width: int = 640

    height: int = 480

    fps: int = 30