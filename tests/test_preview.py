import unittest
import json
from unittest.mock import patch
from pathlib import Path
import sys
import os
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "lerobot_example/scripts")]
from e6 import command, main

EXAMPLE = json.loads((ROOT / "configs/e6.example.json").read_text())
CFG = dict(EXAMPLE, leader_ip="192.0.2.1", follower_ip="192.0.2.2",
           wrist_serial="fixture", server_host="demo.invalid", task="sort")


class Offline(unittest.TestCase):
    def test_empty_config(self):
        for mode in ("record", "teleoperate", "infer"):
            with self.assertRaises(ValueError):
                command(mode, EXAMPLE)

    def test_preview(self):
        with patch.object(sys, "argv", ["e6.py", "infer"]), patch.object(Path, "read_text", return_value=json.dumps(CFG)), patch("subprocess.run") as run:
            main()
            run.assert_not_called()

    def test_no_enable(self):
        with patch.dict(os.environ, {"E6_ALLOW_HARDWARE": ""}), patch.object(sys, "argv", ["e6.py", "infer", "--execute"]), patch.object(Path, "read_text", return_value=json.dumps(CFG)), patch("subprocess.run") as run:
            with self.assertRaises(SystemExit):
                main()
            run.assert_not_called()

    def test_grade(self):
        for g in "abc":
            args = command("record", CFG, g)
            self.assertIn("--dataset.push_to_hub=false", args)
            self.assertIn("--dataset.repo_id=dobot/sort_grade_" + g, args)
        with self.assertRaises(ValueError):
            command("record", CFG)

    def test_addresses(self):
        with self.assertRaises(ValueError):
            command("teleoperate", dict(CFG, leader_ip=CFG["follower_ip"]))
        with self.assertRaises(ValueError):
            command("infer", dict(CFG, server_host="https://demo.invalid"))


if __name__ == "__main__":
    unittest.main()
