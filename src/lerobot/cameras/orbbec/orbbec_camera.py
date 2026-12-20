# Copyright 2024
#
# Orbbec RGB-D Camera for LeRobot
#
# RGB:
#     return to LeRobot
#     -> observation.images.xxx.mp4
#
# Depth:
#     save separately
#     -> depths/chunk-000/observation.depth.xxx/episode_xxxxxx/frame_xxxxxx.npy


import os
import time
import queue
import multiprocessing as mp

from pathlib import Path

import numpy as np
import cv2


try:
    import pyorbbecsdk
except ImportError:
    raise ImportError(
        "请安装 Orbbec SDK Python接口"
    )



# =====================================================
# Orbbec后台采集进程
# =====================================================


def orbbec_worker(
        serial_number,
        frame_queue,
        status_queue
):

    try:

        from pyorbbecsdk import (
            Pipeline,
            Config,
            Context,
            OBSensorType,
            OBFormat,
        )


        ctx = Context()

        device_list = ctx.query_devices()
        device = None

        for i in range(device_list.get_count()):
            dev = device_list.get_device_by_index(i)
            sn = dev.get_device_info().get_serial_number()
            if sn == serial_number:
                device = dev
                break

        if device is None:
            raise RuntimeError(
                f"没有找到Orbbec设备:{serial_number}"
            )

        pipeline = Pipeline()
        config = Config()

        # RGB
        config.enable_stream(
            OBSensorType.COLOR_SENSOR,
            640,
            480,
            OBFormat.RGB,
            30
        )

        # Depth
        config.enable_stream(
            OBSensorType.DEPTH_SENSOR,
            640,
            480,
            OBFormat.Y16,
            30
        )

        pipeline.start(config)

        status_queue.put(
            (
                "ok",
                "Orbbec started"
            )
        )

        while True:
            frames = pipeline.wait_for_frames(100)

            if frames is None:
                continue

            color_frame = frames.get_color_frame()
            depth_frame = frames.get_depth_frame()

            if color_frame is None or depth_frame is None:
                continue

            # RGB
            color_data = np.frombuffer(
                color_frame.get_data(),
                dtype=np.uint8
            )
            rgb = color_data.reshape(480, 640, 3)
            #rgb = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

            # Depth
            depth_data = np.frombuffer(
                depth_frame.get_data(),
                dtype=np.uint16
            )
            depth = depth_data.reshape(480, 640)

            # 策略：严格入队，避免丢弃历史帧引发视频流黑屏断档
            try:
                frame_queue.put(
                    (rgb.copy(), depth.copy()), 
                    timeout=1.0
                )
            except queue.Full:
                pass


    except Exception as e:
        status_queue.put(
            (
                "error",
                str(e)
            )
        )


# =====================================================
# LeRobot Camera类
# =====================================================


class OrbbecCamera:

    def __init__(
            self,
            config=None,
            startup_timeout=10
    ):

        self.config = config

        if hasattr(config, "index_or_path"):
            self.serial_number = config.index_or_path
        else:
            self.serial_number = None


        if hasattr(config, "dataset_dir"):
            dataset_root = Path(config.dataset_dir)
        else:
            dataset_root = Path("./dataset")

        self.camera_name = getattr(
            config,
            "camera_name",
            "left_wrist"
        )

        self.depth_root = (
            dataset_root /
            "depths" /
            "chunk-000" /
            f"observation.depth.{self.camera_name}"
        )

        self.current_episode = 0
        self.frame_idx = 0

        # multiprocessing
        ctx = mp.get_context("spawn")

        # 策略：扩充缓冲队列
        self.frame_queue = ctx.Queue(maxsize=30)
        self.status_queue = ctx.Queue()
        self.process = None

        self.last_rgb = np.zeros((480, 640, 3), dtype=np.uint8)
        self.last_depth = np.zeros((480, 640), dtype=np.uint16)

        self.is_opened = False
        
        # 策略：落盘状态锁
        self.is_recording = False

        self.start()


    def start(self):

        ctx = mp.get_context("spawn")
        self.process = ctx.Process(
            target=orbbec_worker,
            args=(
                self.serial_number,
                self.frame_queue,
                self.status_queue
            ),
            daemon=True
        )
        self.process.start()

        start_time=time.time()

        while time.time()-start_time < 10:
            if not self.status_queue.empty():
                status, msg = self.status_queue.get()
                if status=="ok":
                    self.is_opened=True
                    print("[Orbbec] started")
                    return
                else:
                    raise RuntimeError(msg)
            time.sleep(0.05)

        raise TimeoutError("Orbbec启动超时")


    def read(self):

        if not self.is_opened:
            return (False, self.last_rgb, self.last_depth)

        try:
            rgb, depth = self.frame_queue.get(timeout=0.1)
            self.last_rgb = rgb
            self.last_depth = depth
        except queue.Empty:
            pass

        # 策略：强制同步落盘。无论是否为超时复用，确保 .npy 和 mp4 帧数绝对 1:1 匹配
        if getattr(self, "is_recording", False):
            self.save_depth()

        return (
            True,
            self.last_rgb.copy(),
            self.last_depth.copy()
        )


    def save_depth(self):

        episode_dir = (
            self.depth_root /
            f"episode_{self.current_episode:06d}"
        )
        
        episode_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        save_path = (
            episode_dir /
            f"frame_{self.frame_idx:06d}.npy"
        )

        np.save(
            save_path,
            self.last_depth.astype(np.uint16),
            allow_pickle=False
        )
        self.frame_idx += 1


    def new_episode(self):

        self.current_episode += 1
        self.frame_idx = 0
        
        # 策略：放行落盘
        self.is_recording = True

        print(
            f"[Orbbec] "
            f"start episode "
            f"{self.current_episode:06d}"
        )


    def finish_episode(self):
        
        # 策略：拦截冗余写入
        self.is_recording = False
        
        print(
            f"[Orbbec] "
            f"finish episode "
            f"{self.current_episode:06d} "
            f"frames={self.frame_idx}"
        )


    def release(self):

        if self.process and self.process.is_alive():
            self.process.terminate()
            self.process.join()

        self.is_opened=False