"""Build E6 commands locally. Hardware requires explicit opt-in."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
TASKS = {"a": "将表皮稍微变红的好果放入红线靠近外端一侧",
         "b": "将表皮半数变红的普通果放入红线和黄线中间",
         "c": "将表皮几乎全部变红的坏果放入黄线靠近外端一侧"}


def command(mode, cfg, grade=None):
    def required(key):
        value = cfg[key].strip()
        if not value:
            raise ValueError(f"Missing {key}")
        return value

    follower = str(ipaddress.IPv4Address(required("follower_ip")))
    required("wrist_serial")
    if type(cfg["front_index"]) is not int or cfg["front_index"] < 0:
        raise ValueError("Invalid front_index")
    # The follower opens left_wrist through its dedicated Orbbec worker.
    cameras = {name: dict(type="opencv", index_or_path=index, width=640, height=480, fps=30)
               for name, index in (("front", cfg["front_index"]), ("left_wrist", 1))}
    args = ["--robot.type=dobot_follower", f"--robot.follower_ip={follower}",
            "--robot.cameras=" + json.dumps(cameras)]
    if mode == "infer":
        host = required("server_host")
        if any(c in host for c in "/:@?# ") or not 1 <= int(cfg["server_port"]) <= 65535:
            raise ValueError("Use a bare hostname and a valid port")
        client = ROOT / "lerobot_example/scripts/lerobot_robot_client.py"
        return [sys.executable, str(client), *args, "--use_ssl=true",
                "--server_host=" + host, "--server_port=" + str(cfg["server_port"]),
                "--server_path=" + cfg["server_path"], "--task=" + required("task"),
                "--robot_config_name=" + required("robot_config"),
                "--actions_per_chunk=25", "--fps=15", '--action_output_keys=["action"]',
                "--rtc_enabled=true", "--rtc_lookahead_ratio=0.4", "--rtc_blend_steps=5",
                "--rtc_action_ema_alpha=0.4", "--rtc_safety_margin_steps=2",
                "--rtc_latency_window=5", "--aggregate_fn_name=conservative"]
    leader = str(ipaddress.IPv4Address(required("leader_ip")))
    if follower == leader:
        raise ValueError("Leader and follower must be distinct")
    args += ["--teleop.type=dobot_leader", "--teleop.leader_ip=" + leader,
             "--teleop.follower_ip=" + follower]
    if mode == "record":
        if grade not in TASKS:
            raise ValueError("Select --grade a, b or c")
        name = "sort_grade_" + grade
        target = ROOT / "dataset" / name / time.strftime("%y%m%d%H%M%S")
        args += ["--dataset.root=" + str(target), "--dataset.repo_id=dobot/" + name,
                 "--dataset.single_task=" + TASKS[grade], "--dataset.fps=30",
                 "--dataset.num_episodes=5", "--dataset.push_to_hub=false",
                 "--dataset.episode_time_s=35", "--dataset.reset_time_s=15"]
    elif mode != "teleoperate":
        raise ValueError(mode)
    return [sys.executable, "-m", "lerobot." + mode, *args]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["teleoperate", "record", "infer"])
    parser.add_argument("--grade", choices=list(TASKS))
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    cfg = json.loads((ROOT / "configs/e6.local.json").read_text("utf-8-sig"))
    cmd = command(args.mode, cfg, args.grade)
    if not args.execute:
        print(f"{args.mode} arguments built. No connection attempted.")
        return
    if os.getenv("E6_ALLOW_HARDWARE") != "YES":
        parser.error("Hardware disabled. Read docs/OPERATIONS.md first.")
    env = dict(os.environ, E6_WRIST_SN=cfg["wrist_serial"].strip(), PYTHONPATH=str(ROOT / "src"))
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    main()
