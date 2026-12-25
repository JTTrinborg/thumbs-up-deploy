"""Webcam in, deploys out. Hold a thumb for 2 seconds to ship or roll back."""
import argparse
import sys
import threading
import time
from pathlib import Path

import cv2
import mediapipe as mp

import deploy
from hold import HoldToConfirm

MIN_SCORE = 0.6     # how sure the model must be, from 0 to 1
MODEL = Path(__file__).parent.parent / "models" / "gesture_recognizer.task"
WINDOW = "Thumbs Up Deploy"

# OpenCV colours are blue, green, red
WHITE, DARK = (255, 255, 255), (25, 25, 25)
GREEN, RED, AMBER = (90, 200, 60), (70, 70, 230), (40, 180, 250)


class Worker:
    """Runs one deploy at a time in the background, so the video keeps moving."""

    def __init__(self, repo, dry_run):
        self.repo = repo
        self.dry_run = dry_run
        self.busy = False
        self.show("Dry run, nothing is deployed" if dry_run else "Ready", WHITE)

    def show(self, text, colour):
        self.text, self.colour = text, colour
        print(text, flush=True)

    def start(self, gesture):
        if self.busy:
            return      # one deploy at a time
        ship = gesture == "Thumb_Up"
        if self.dry_run:
            self.show("Dry run, would SHIP" if ship else "Dry run, would ROLL BACK", GREEN)
            return
        self.busy = True
        self.show("Shipping..." if ship else "Rolling back...", AMBER)
        threading.Thread(target=self.work, args=(ship,), daemon=True).start()

    def work(self, ship):
        try:
            result = deploy.ship(self.repo) if ship else deploy.roll_back()
            self.show(result or "Done", GREEN)
        except deploy.DeployError as error:
            self.show(str(error), RED)
        except Exception as error:      # a bug should show on screen, not vanish
            self.show(f"Bug: {error!r}", RED)
        finally:
            self.busy = False


def load_recognizer():
    if not MODEL.exists():
        sys.exit(f"The gesture model is missing. Download it to {MODEL}")
    data = MODEL.read_bytes()
    if len(data) < 1_000_000:       # the real model is about 8 MB
        sys.exit("The model file is too small, probably an error page. Download it again.")
    vision = mp.tasks.vision
    return vision.GestureRecognizer.create_from_options(vision.GestureRecognizerOptions(
        # Passing the bytes avoids trouble with Windows paths.
        base_options=mp.tasks.BaseOptions(model_asset_buffer=data),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1))


def read_thumb(result):
    """Return "Thumb_Up", "Thumb_Down" or None. Everything else is None."""
    if not result.gestures:     # no hand in view
        return None
    best = result.gestures[0][0]
    if best.category_name in ("Thumb_Up", "Thumb_Down") and best.score >= MIN_SCORE:
        return best.category_name
    return None


def draw(frame, thumb, progress, worker):
    height, width = frame.shape[:2]

    # Top: what the program is doing
    cv2.rectangle(frame, (0, 0), (width, 56), DARK, -1)
    write(frame, worker.text, 38, worker.colour)

    # Bottom: the bar that fills while you hold
    cv2.rectangle(frame, (0, height - 56), (width, height), DARK, -1)
    if thumb and not worker.busy:
        colour = GREEN if thumb == "Thumb_Up" else RED
        cv2.rectangle(frame, (0, height - 56), (int(width * progress), height), colour, -1)
    if worker.busy:
        label = "Please wait"
    else:
        label = {"Thumb_Up": "Hold to ship", "Thumb_Down": "Hold to roll back"}.get(
            thumb, "Show a thumb")
    write(frame, label, height - 20, WHITE)


def write(frame, text, y, colour):
    font, scale = cv2.FONT_HERSHEY_SIMPLEX, 0.8
    text_width = cv2.getTextSize(text, font, scale, 2)[0][0]
    scale = max(0.4, min(scale, scale * (frame.shape[1] - 32) / max(text_width, 1)))
    cv2.putText(frame, text, (16, y), font, scale, colour, 2, cv2.LINE_AA)


def open_camera(number):
    # DirectShow usually opens much faster on Windows than the default.
    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    camera = cv2.VideoCapture(number, backend)
    if not camera.isOpened():
        sys.exit("No camera. Close other camera apps, check the privacy settings, or try --camera 1")
    return camera


def main():
    parser = argparse.ArgumentParser(description="Deploy with your thumb")
    parser.add_argument("--repo", help="owner/name on GitHub")
    parser.add_argument("--dry-run", action="store_true", help="only show what it would do")
    parser.add_argument("--camera", type=int, default=0, help="webcam number")
    args = parser.parse_args()
    if not args.dry_run and not args.repo:
        parser.error("give --repo owner/name, or use --dry-run")

    recognizer = load_recognizer()
    camera = open_camera(args.camera)
    worker = Worker(args.repo, args.dry_run)
    hold = HoldToConfirm()
    start = time.monotonic()
    timestamp = -1
    missed = 0
    print("Press q in the video window to stop")

    try:
        while True:
            ok, frame = camera.read()
            if not ok:
                missed += 1
                if missed > 50:
                    sys.exit("The camera stopped sending pictures")
                time.sleep(0.05)
                continue
            missed = 0
            frame = cv2.flip(frame, 1)      # like a mirror
            now = time.monotonic()

            # The timestamp must go up on every frame, even within one millisecond.
            timestamp = max(timestamp + 1, int((now - start) * 1000))
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            thumb = read_thumb(recognizer.recognize_for_video(image, timestamp))

            progress, action = hold.update(thumb, now)
            if action:
                worker.start(action)

            draw(frame, thumb, progress, worker)
            cv2.imshow(WINDOW, frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    except KeyboardInterrupt:
        pass
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()