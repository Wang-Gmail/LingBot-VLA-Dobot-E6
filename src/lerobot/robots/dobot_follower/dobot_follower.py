# Modified for E6 distribution.
# Modified for the Dobot E6 integration and private distribution.
import sys
import os
import time
import cv2
import logging
import queue
import multiprocessing as mp
from typing import Dict, Any
from pathlib import Path
import numpy as np

# ==========================================================
# 越疆SDK路径精准定位
# ==========================================================
current_file_path = Path(__file__).resolve()
sdk_path = current_file_path.parents[4] / "TCP-IP-CR-Python-V4"

if str(sdk_path) not in sys.path:
    sys.path.append(str(sdk_path))

from .config_dobot_follower import DobotFollowerConfig
from dobot_sdk import DobotRobot
# Params 由外部调用者通过 config 传入，不再硬编码 import

logger = logging.getLogger(__name__)


# ==========================================================
# 奥比中光独立进程工作函数（多格式自适应协商，彻底解决 RGB 黑屏）
# ==========================================================
def camera_worker(serial_number, frame_queue, status_queue):
    pipeline = None
    try:
        from pyorbbecsdk import Context, Pipeline, Config, OBFormat, OBSensorType
        ctx = Context()
        device_list = ctx.query_devices()
        if device_list.get_count() == 0:
            msg = "❌ [相机进程] 未检测到奥比中光设备！请检查 USB 连接。"
            print(msg)
            status_queue.put(("error", msg))
            return

        target_device = None
        for i in range(device_list.get_count()):
            dev = device_list.get_device_by_index(i)
            if dev.get_device_info().get_serial_number() == serial_number:
                target_device = dev
                break

        if target_device is None:
            raise RuntimeError("Configured wrist camera missing")

        pipeline = Pipeline(target_device)
        config = Config()

        # --- RGB 流自适应协商（优先 MJPG 和 YUYV，彻底解决黑屏问题） ---
        color_profiles = pipeline.get_stream_profile_list(OBSensorType.COLOR_SENSOR)
        color_profile = None
        color_format = None
        for w, h, fmt, fps in [
            (640, 480, OBFormat.MJPG, 30),
            (640, 480, OBFormat.YUYV, 30),
            (640, 480, OBFormat.RGB, 30),
        ]:
            try:
                color_profile = color_profiles.get_video_stream_profile(w, h, fmt, fps)
                color_format = fmt
                print(f"✅ [相机进程] 彩色流成功协商: {w}x{h}@{fps}fps fmt={fmt}")
                break
            except Exception:
                continue

        if color_profile is None:
            raise RuntimeError("彩色流 640x480@30fps 协商失败")
        config.enable_stream(color_profile)

        # --- 深度流配置 ---
        depth_profiles = pipeline.get_stream_profile_list(OBSensorType.DEPTH_SENSOR)
        depth_profile = None
        for w, h, fmt, fps in [(640, 480, OBFormat.Y16, 30)]:
            try:
                depth_profile = depth_profiles.get_video_stream_profile(w, h, fmt, fps)
                print(f"✅ [相机进程] 深度流使用 {w}x{h}@{fps}fps fmt={fmt}")
                break
            except Exception:
                continue
        if depth_profile is None:
            raise RuntimeError("深度流 640x480@30fps Y16 协商失败")
        config.enable_stream(depth_profile)

        pipeline.start(config)
        print(f"✅ [相机进程] 奥比中光相机 [{serial_number}] 启动成功！")
        status_queue.put(("ok", "started"))

        while True:
            frames = pipeline.wait_for_frames(500)
            if frames is None:
                continue

            color_frame = frames.get_color_frame()
            depth_frame = frames.get_depth_frame()

            if color_frame is None or depth_frame is None:
                continue

            w, h = color_frame.get_width(), color_frame.get_height()
            raw_data = color_frame.get_data()

            # 根据实际协商的格式进行正确解码
            if color_format == OBFormat.MJPG:
                jpg_data = np.frombuffer(raw_data, dtype=np.uint8)
                new_bgr = cv2.imdecode(jpg_data, cv2.IMREAD_COLOR)
            elif color_format == OBFormat.YUYV:
                yuyv_data = np.frombuffer(raw_data, dtype=np.uint8).reshape((h, w, 2))
                new_bgr = cv2.cvtColor(yuyv_data, cv2.COLOR_YUV2BGR_YUY2)
            else:
                color_data = np.frombuffer(raw_data, dtype=np.uint8).reshape((h, w, 3))
                new_bgr = cv2.cvtColor(color_data, cv2.COLOR_RGB2BGR)

            dw, dh = depth_frame.get_width(), depth_frame.get_height()
            depth_data = np.frombuffer(depth_frame.get_data(), dtype=np.uint16).reshape((dh, dw))

            if new_bgr is not None and depth_data is not None:
                if depth_data.shape[:2] != new_bgr.shape[:2]:
                    depth_data = cv2.resize(depth_data, (new_bgr.shape[1], new_bgr.shape[0]), interpolation=cv2.INTER_NEAREST)

                if frame_queue.full():
                    try:
                        frame_queue.get_nowait()
                    except queue.Empty:
                        pass
                frame_queue.put((new_bgr, depth_data))

    except Exception as e:
        msg = f"❌ [相机进程] 异常退出: {e}"
        print(msg)
        try:
            status_queue.put(("error", msg))
        except Exception:
            pass
    finally:
        if pipeline:
            pipeline.stop()


class OrbbecCamera:
    def __init__(self, serial_number: str, startup_timeout: float = 10.0):
        self.serial_number = serial_number
        ctx = mp.get_context("spawn")
        self.frame_queue = ctx.Queue(maxsize=1)
        self.status_queue = ctx.Queue(maxsize=10)
        self.process = None
        self.is_opened = False

        self.last_bgr = np.zeros((480, 640, 3), dtype=np.uint8)
        self.last_depth = np.zeros((480, 640), dtype=np.uint16)

        self.start_camera(startup_timeout)

    def start_camera(self, startup_timeout: float):
        ctx = mp.get_context("spawn")
        self.process = ctx.Process(
            target=camera_worker,
            args=(self.serial_number, self.frame_queue, self.status_queue),
            daemon=True,
        )
        self.process.start()

        deadline = time.time() + startup_timeout
        while time.time() < deadline:
            if not self.status_queue.empty():
                status, msg = self.status_queue.get()
                if status == "ok":
                    self.is_opened = True
                    return
                else:
                    print(f"⚠️ [OrbbecCamera] 启动失败: {msg}")
                    self.is_opened = False
                    return
            if not self.process.is_alive():
                self.is_opened = False
                return
            time.sleep(0.05)
        self.is_opened = True

    def read(self):
        if not self.is_opened:
            return False, self.last_bgr.copy(), self.last_depth.copy()
        try:
            bgr, depth = self.frame_queue.get(timeout=0.005)
            self.last_bgr = bgr
            self.last_depth = depth
        except queue.Empty:
            pass
        return True, self.last_bgr.copy(), self.last_depth.copy()

    def release(self):
        if self.process and self.process.is_alive():
            self.process.terminate()
            self.process.join(timeout=1.0)
        self.is_opened = False


# ==========================================================
# 主 DobotFollower 驱动类
# ==========================================================
class DobotFollower:
    """
    越疆CR系列 从机械臂 (双相机 + 多进程奥比深度 + 官方SDK控制 + 主从吸盘同步)
    """

    def __init__(self, config: DobotFollowerConfig):
        self.config = config
        self.robot = None
        self.is_connected = False
        self.name = "dobot_follower"

        self.cameras = getattr(config, "cameras", {})
        self.caps = {}

        self.last_joints = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        self.current_gripper = 0.0
        self.frame_index = 0

        self.empty_color_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        self.empty_depth_frame = np.zeros((480, 640), dtype=np.uint16)

        # 特征声明：必须包含 joint_1 到 joint_6、gripper，以及对应相机和深度
        self.action_features = {f"joint_{i}": float for i in range(1, 7)}
        self.action_features["gripper"] = float

        self.observation_features = {f"joint_{i}": float for i in range(1, 7)}
        self.observation_features["gripper"] = float

        for cam_key in self.cameras.keys():
            self.observation_features[cam_key] = (480, 640, 3)
            if cam_key == "left_wrist":
                self.observation_features[f"{cam_key}_depth"] = {
                    "dtype": "uint16",
                    "shape": (480, 640)
                }

        print("✅ Dobot follower 初始化完成")

    def connect(self, calibrate=False, **kwargs):
        if os.environ.get("E6_ALLOW_HARDWARE") != "YES":
            raise RuntimeError("E6 hardware disabled")
        # ==================================================
        # 1. 相机初始化（带 DSHOW 兜底与多进程奥比加载）
        # ==================================================
        for cam_key in self.cameras.keys():
            if cam_key == "front":
                cam_cfg = self.cameras.get(cam_key)
                cam_id = getattr(cam_cfg, "index_or_path", 0) if cam_cfg else 0
                if str(cam_id).isdigit():
                    cam_id = int(cam_id)
                
                print(f"📷 正在打开普通相机 [front] 索引: {cam_id}")
                cap = cv2.VideoCapture(cam_id, cv2.CAP_DSHOW)
                if not cap.isOpened() and cam_id != 0:
                    raise RuntimeError("Configured front camera missing")

                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                cap.set(cv2.CAP_PROP_FPS, 30)

                if cap.isOpened():
                    self.caps["front"] = cap
                    print("✅ 普通相机 [front] 启动成功！")
                else:
                    print("❌ 错误：普通相机 [front] 无法打开！")

            elif cam_key == "left_wrist":
                print(f"📷 正在启动多进程 Orbbec 相机 [left_wrist] (configured device)...")
                try:
                    orbbec_cam = OrbbecCamera(serial_number=os.environ["E6_WRIST_SN"])
                    if orbbec_cam.is_opened:
                        self.caps["left_wrist"] = orbbec_cam
                        print("✅ Orbbec 相机 [left_wrist] 启动成功！")
                    else:
                        print("❌ Orbbec 相机 [left_wrist] 启动失败！")
                except Exception as e:
                    print(f"❌ Orbbec 相机初始化异常: {e}")

        # ==================================================
        # 2. 越疆机械臂连接与初始位姿同步
        # ==================================================
        if self.is_connected:
            return

        follower_ip = getattr(self.config, "follower_ip", "")
        print(f"📡 连接从臂 IP: {follower_ip}")

        try:
            if not follower_ip or not {"front","left_wrist"}.issubset(self.caps):
                raise RuntimeError("Both configured cameras and follower address required")
            self.robot = DobotRobot(follower_ip)
            self.robot.Connect()
            self.robot.robot_control.RequestControl()
            time.sleep(0.2)
            self.robot.robot_control.ClearError()

            response = self.robot.robot_control.EnableRobot()
            if "Failed" in str(response):
                raise RuntimeError("机器人使能失败")

            # 连接后立刻获取实际关节姿态同步
            try:
                joint_resp = self.robot.feedback.GetActualJointPose()
                if joint_resp and isinstance(joint_resp, list) and len(joint_resp) >= 6:
                    self.last_joints = [float(x) for x in joint_resp[:6]]
            except Exception:
                pass

            self.is_connected = True
            print("🤖 从臂连接成功并已同步初始位姿！")

        except Exception as e:
            print(f"❌ 机器人连接失败: {e}")
            sys.exit(1)

    def send_action(self, action: Dict[str, float]):
        if not self.robot or not self.is_connected:
            return action

        try:
            # 1. 关节位置控制（ServoJ）
            self.last_joints = [action.get(f"joint_{i}", 0.0) for i in range(1, 7)]
            # print(f"🤖 ServoJ → {[round(j, 3) for j in self.last_joints]}  gripper={action.get('gripper', 0):.3f}")
            if hasattr(self.robot.motion, "ServoJ"):
                self.robot.motion.ServoJ(self.last_joints)

            # 2. 同步接收主臂发来的 gripper 状态，控制从臂物理吸盘
            gripper_val = action.get("gripper", None)
            if gripper_val is not None:
                self.current_gripper = float(gripper_val)
                do_status = 1 if self.current_gripper > 0.5 else 0

                for attr_name in dir(self.robot):
                    if attr_name.startswith('_'):
                        continue
                    sub_obj = getattr(self.robot, attr_name)
                    if sub_obj is not None:
                        for func_name in ["ToolDOInstant", "ToolDO", "SetToolPower"]:
                            if hasattr(sub_obj, func_name):
                                try:
                                    func = getattr(sub_obj, func_name)
                                    if func_name == "SetToolPower":
                                        func(1)
                                    else:
                                        func(1, do_status)
                                except Exception:
                                    pass
        except Exception as e:
            print(f"❌ send_action 异常: {e}")

        return action

    def get_observation(self):
        obs = {}

        for i in range(6):
            obs[f"joint_{i+1}"] = float(self.last_joints[i])
        obs["gripper"] = float(self.current_gripper)

        for cam_key in self.cameras.keys():
            obs[cam_key] = self.empty_color_frame
            if cam_key == "left_wrist":
                obs[f"{cam_key}_depth"] = self.empty_depth_frame

        if "front" in self.caps:
            try:
                ret, frame = self.caps["front"].read()
                if ret and frame is not None:
                    if frame.shape[:2] != (480, 640):
                        frame = cv2.resize(frame, (640, 480))
                    #obs["front"] = frame
                    obs["front"] = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            except Exception:
                pass

        if "left_wrist" in self.caps:
            try:
                cam = self.caps["left_wrist"]
                ret, rgb, depth = cam.read()
                if ret and rgb is not None:
                    if rgb.shape[:2] != (480, 640):
                        rgb = cv2.resize(rgb, (640, 480))
                    #obs["left_wrist"] = rgb
                    obs["left_wrist"] = cv2.cvtColor(rgb, cv2.COLOR_BGR2RGB)
                if depth is not None:
                    if depth.shape != (480, 640):
                        depth = cv2.resize(depth, (640, 480), interpolation=cv2.INTER_NEAREST)
                    depth_uint16 = depth.astype(np.uint16)
                    obs["left_wrist_depth"] = depth_uint16

                    # 旁路自动落盘 .npy 深度文件
                    try:
                        root_dir = getattr(self.config, "root", None)
                        if root_dir:
                            depth_dir = Path(root_dir) / "depths" / "chunk-000"
                            depth_dir.mkdir(parents=True, exist_ok=True)
                            np.save(depth_dir / f"frame_{self.frame_index:06d}.npy", depth_uint16)
                    except Exception:
                        pass
            except Exception:
                pass

        self.frame_index += 1
        return obs

    capture_observation = get_observation

    def disconnect(self):
        for cam in self.caps.values():
            try:
                cam.release()
            except:
                pass
        self.caps.clear()

        try:
            if self.robot and self.is_connected:
                self.robot.robot_control.DisableRobot()
                self.robot.Disconnect()
                self.is_connected = False
        except Exception:
            pass

    def calibrate(self):
        pass

    @property
    def is_calibrated(self) -> bool:
        """Dobot E6 在校准模式下连接时自动完成校准，始终返回 True."""
        return True