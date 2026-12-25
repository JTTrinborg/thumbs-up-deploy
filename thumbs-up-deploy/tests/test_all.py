import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "controller"))
import deploy
from hold import HoldToConfirm

SHA = "a" * 40


class Hold(unittest.TestCase):
    def play(self, frames):
        hold = HoldToConfirm(seconds=2.0, grace=0.3)
        return [act for now, g in frames if (act := hold.update(g, now)[1])]

    def test_fires_once_when_held(self):
        self.assertEqual(self.play([(t / 10, "Thumb_Up") for t in range(60)]), ["Thumb_Up"])

    def test_short_gesture_does_nothing(self):
        self.assertEqual(self.play([(t / 10, "Thumb_Up" if t < 15 else None) for t in range(60)]), [])

    def test_flicker_is_forgiven(self):
        self.assertEqual(self.play([(t / 10, None if t == 9 else "Thumb_Up") for t in range(30)]), ["Thumb_Up"])

    def test_switching_gesture_restarts(self):
        self.assertEqual(self.play([(t / 10, "Thumb_Up" if t < 15 else "Thumb_Down") for t in range(30)]), [])

    def test_can_fire_again_after_release(self):
        frames = [(t / 10, None if 25 <= t < 35 else "Thumb_Up") for t in range(60)]
        self.assertEqual(self.play(frames), ["Thumb_Up", "Thumb_Up"])


class Ship(unittest.TestCase):
    def ship(self, status="completed", conclusion="success", live="old", rollout_ok=True):
        self.calls = []

        def fake(*cmd):
            self.calls.append(" ".join(cmd))
            if cmd[0] == "gh":
                return json.dumps([{"headSha": SHA, "status": status, "conclusion": conclusion}])
            if "get" in cmd:
                return live
            if "status" in cmd and not rollout_ok:
                raise deploy.DeployError("timeout")
            return ""

        with patch.object(deploy, "run", fake):
            return deploy.ship("Me/Repo")

    def test_ships_green_commit(self):
        self.assertEqual(self.ship(), "Shipped aaaaaaa")
        self.assertTrue(any(f"web=ghcr.io/me/repo:{SHA}" in c for c in self.calls))

    def test_red_or_running_pipeline_blocks(self):
        for state in ({"conclusion": "failure"}, {"status": "in_progress", "conclusion": ""}):
            with self.assertRaises(deploy.DeployError):
                self.ship(**state)
            self.assertFalse(any("set image" in c for c in self.calls))

    def test_already_live(self):
        self.assertEqual(self.ship(live=f"ghcr.io/me/repo:{SHA}"), "Already live")

    def test_failed_rollout_undoes_itself(self):
        with self.assertRaises(deploy.DeployError):
            self.ship(rollout_ok=False)
        self.assertIn("rollout undo", self.calls[-1])


class Version(unittest.TestCase):
    def test_version_file(self):
        version = json.loads((ROOT / "app" / "version.json").read_text())
        self.assertEqual(set(version), {"name", "message", "colour"})


if __name__ == "__main__":
    unittest.main()
