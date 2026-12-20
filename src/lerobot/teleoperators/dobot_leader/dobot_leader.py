# Modified for the Dobot E6 integration and private distribution.
import sys
import os
import time
from typing import Dict, Any
from pynput import keyboard

# 自动挂载越疆官方 SDK 目录
current_file_path = os.path.abspath(__file__)
sdk_path = os.path.abspath(os.path.join(current_file_path, "../../../../../TCP-IP-CR-Python-V4"))
if sdk_path not in sys.path:
    sys.path.append(sdk_path)

from .config_dobot_leader import DobotLeaderConfig
from dobot_sdk import DobotRobot

class DobotLeader:
    """越疆主从机械臂 - 主臂控制类（主臂自身物理吸盘同步开启版）"""
    
    def __init__(self, config: DobotLeaderConfig):
        self.config = config
        self.robot = None
        self.is_connected = False
        self.name = "dobot_leader"
        
        self.gripper_state = 0.0
        
        # 启动后台键盘监听：按下 A 键时，主臂自身物理吸盘立即响应
        def on_press(key):
            try:
                if key.char == 'a' or key.char == 'A':
                    self.gripper_state = 1.0 if self.gripper_state == 0.0 else 0.0
                    do_status = 1 if self.gripper_state > 0.5 else 0
                    
                    # 【核心修复】让主臂自己也通过底层的 io 模块执行物理吸盘开关
                    if self.robot and self.is_connected:
                        success = False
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
                                            success = True
                                        except Exception:
                                            pass
                        if success:
                            print(f"⚡ [主臂物理同步] 主臂吸盘状态已成功切换为 -> {do_status}")

                    status_str = "🟢 开启吸取" if self.gripper_state == 1.0 else "🔴 关闭吸取"
                    print(f"\n🧲 [主臂联动] 键盘 A 触发 --> 主从吸盘状态已同步切换为: {status_str}\n")
            except AttributeError:
                pass

        listener = keyboard.Listener(on_press=on_press)
        listener.daemon = True
        listener.start()
        
        self.action_features = {
            "joint_1": float,
            "joint_2": float,
            "joint_3": float,
            "joint_4": float,
            "joint_5": float,
            "joint_6": float,
            "gripper": float,
        }
        print("✅ Dobot 主臂已实例化（主臂物理同步开启版）！")

    def connect(self, calibrate: bool = False, **kwargs):
        if os.environ.get("E6_ALLOW_HARDWARE") != "YES":
            raise RuntimeError("E6 hardware disabled")
        if self.is_connected and self.robot:
            return

        leader_ip = getattr(self.config, "leader_ip", "")
        print(f"📡 [主臂] 准备连接... IP: {leader_ip}")
        
        try:
            self.robot = DobotRobot(leader_ip)
            self.robot.Connect()
            
            if hasattr(self.robot, "StartFeedbackMonitor"):
                self.robot.StartFeedbackMonitor()
            elif hasattr(self.robot, "start_feedback_monitor"):
                self.robot.start_feedback_monitor()

            self.robot.robot_control.RequestControl()
            time.sleep(0.2)
            self.robot.robot_control.ClearError()
            time.sleep(0.2)
            
            response = self.robot.robot_control.EnableRobot()
            if "Failed" in str(response):
                print(f"❌ [{leader_ip}] 主臂使能失败！")
                return
            
            time.sleep(0.5)
            
            # 主臂连接成功后，顺便初始化开启自己的末端供电
            for attr_name in dir(self.robot):
                sub_obj = getattr(self.robot, attr_name)
                if sub_obj is not None and hasattr(sub_obj, "SetToolPower"):
                    try:
                        sub_obj.SetToolPower(1)
                    except Exception:
                        pass

            self.is_connected = True
            time.sleep(0.5)
            
            try:
                self.robot.robot_control.StartDrag()
                print(f"🚀 [{leader_ip}] 主臂使能成功，且已自动开启拖拽模式！")
            except Exception as e:
                print(f"⚠️ [{leader_ip}] 开启拖拽模式提示: {e}")
                
        except Exception as e:
            print(f"❌ [{leader_ip}] 主臂连接异常: {e}")
            self.is_connected = False
            # 【新增防崩保护】连不上直接退出，拒绝返回空字典引发 KeyError
            print("🚨 致命错误：主臂连接失败！强制退出程序以防止数据集录制崩溃。")
            print("💡 提示：如果是 TCP 超时，请重启主臂控制箱以释放被死锁的端口。")
            sys.exit(1)

    def disconnect(self):
        try:
            if self.robot and self.is_connected:
                if hasattr(self.robot, "StopFeedbackMonitor"):
                    self.robot.StopFeedbackMonitor()
                self.robot.robot_control.StopDrag()
                self.robot.robot_control.DisableRobot()
                self.robot.Disconnect()
                self.is_connected = False
                print("主臂已安全断开。")
        except Exception as e:
            print(f"断开主臂发生异常: {e}")

    def get_action(self) -> Dict[str, float]:
        if not self.robot or not self.is_connected:
            return {}
        try:
            angles = None
            for attr_name in ["feed", "feedback", "robot_state", "status"]:
                if hasattr(self.robot, attr_name):
                    sub_obj = getattr(self.robot, attr_name)
                    if hasattr(sub_obj, "joint_state") and hasattr(sub_obj.joint_state, "q_actual"):
                        angles = sub_obj.joint_state.q_actual
                        break
                    elif hasattr(sub_obj, "QActual"):
                        angles = sub_obj.QActual
                        break

            if angles is None and hasattr(self.robot, "robot_control"):
                raw_angles = self.robot.robot_control.GetAngle()
                if isinstance(raw_angles, str):
                    start = raw_angles.find('{')
                    end = raw_angles.find('}')
                    if start != -1 and end != -1:
                        angles = [float(x.strip()) for x in raw_angles[start+1:end].split(',')]
                else:
                    angles = list(raw_angles)[:6]

            if angles is not None and len(angles) >= 6:
                return {
                    "joint_1": float(angles[0]),
                    "joint_2": float(angles[1]),
                    "joint_3": float(angles[2]),
                    "joint_4": float(angles[3]),
                    "joint_5": float(angles[4]),
                    "joint_6": float(angles[5]),
                    "gripper": float(self.gripper_state),
                }
            return {}
        except Exception as e:
            return {}

    def get_observation(self) -> Dict[str, float]:
        return self.get_action()

    def send_action(self, action):
        pass

    def calibrate(self):
        pass