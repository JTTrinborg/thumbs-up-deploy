"""Webcam in, deploys out. Press q to quit."""
import argparse
import threading
import time
from pathlib import Path

import cv2
import mediapipe as mp

import deploy
from hold import HoldToConfirm

MODEL = Path(__file__).parent.parent / "models" / "gesture_recognizer.task"
ACTIONS = {"Thumb_Up": "SHIP", "Thumb_Down": "ROLL BACK"}
COLOURS = {"Thumb_Up": (80, 200, 80), "Thumb_Down": (60, 60, 230)}  # BGR
MIN_SCORE = 0.6


class Worker:
    """Runs one deploy at a time in the background so the video never freezes."""

    def __init__(self, repo, dry_run):
        self.repo, self.dry_run = repo, dry_run
        self.busy, self.message = False, "Ready"

    def start(self, gesture):
        if self.busy:
            return
        self.busy, self.message = True, f"{ACTIONS[gesture]}..."
        threading.Thread(target=self._work, args=(gesture,), daemon=True).start()

    def _work(self, gesture):
        try:
            if self.dry_run:
                time.sleep(1)
                self.message = f"Dry run, would {ACTIONS[gesture]}"
            else:
                self.message = deploy.ship(self.repo) if gesture == "Thumb_Up" else deploy.roll_back()
        except Exception as error:
            self.message = str(error)
        print(time.strftime("%H:%M:%S"), self.message)
        self.busy = False


def read_gesture(result):
    if not result.gestures:
        return None
    best = result.gestures[0][0]
    return best.category_name if best.category_name in ACTIONS and best.score >= MIN_SCORE else None


def draw(frame, gesture, progress, message):
    height, width = frame.shape[:2]
    if gesture:
        cv2.rectangle(frame, (0, height - 30), (int(width * progress), height), COLOURS[gesture], -1)
        cv2.putText(frame, f"HOLD TO {ACTIONS[gesture]}", (20, height - 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, COLOURS[gesture], 3)
    cv2.rectangle(frame, (0, 0), (width, 60), (30, 30, 30), -1)
    cv2.putText(frame, message.splitlines()[0][:70], (20, 42), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="", help="owner/name on GitHub")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true", help="show gestures, deploy nothing")
    args = parser.parse_args()
    if not args.dry_run and "/" not in args.repo:
        parser.error("--repo owner/name is needed unless you use --dry-run")
    if not MODEL.exists():
        parser.error(f"model file missing, download it to {MODEL}")

    vision = mp.tasks.vision
    options = vision.GestureRecognizerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
        running_mode=vision.RunningMode.VIDEO)
    camera = cv2.VideoCapture(args.camera)
    if not camera.isOpened():
        parser.error("no camera, check permissions or try --camera 1")
    worker, hold, start = Worker(args.repo, args.dry_run), HoldToConfirm(), time.monotonic()
    last_ms = -1

    with vision.GestureRecognizer.create_from_options(options) as recognizer:
        while True:
            ok, frame = camera.read()
            if not ok:
                break
            now = time.monotonic()
            last_ms = max(last_ms + 1, int((now - start) * 1000))  # must always increase
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = recognizer.recognize_for_video(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), last_ms)
            progress, action = hold.update(None if worker.busy else read_gesture(result), now)
            if action:
                worker.start(action)
            frame = cv2.flip(frame, 1)
            draw(frame, hold.gesture, progress, worker.message)
            cv2.imshow("Thumbs Up Deploy", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
