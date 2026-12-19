from hashlib import sha256
from pathlib import Path
from threading import Thread, Event
from time import monotonic

from .signal import openness

MODEL = Path(__file__).resolve().parents[1] / 'models/face_landmarker.task'
HASH = '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'


def tracker():
    import mediapipe as mp
    from mediapipe.tasks.python import vision
    if sha256(MODEL.read_bytes()).hexdigest() != HASH:
        raise ValueError('Model checksum mismatch. Run setup again.')
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_faces=1)
    return vision.FaceLandmarker.create_from_options(options)


class Camera:
    frame = result = error = None

    def __init__(self, index, notify):
        self.notify = notify
        self.ready = Event()
        # AVFoundation needs the main run loop for the initial permission dialog.
        import cv2
        self.cap = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
        self.done = Event()
        self.workers = [Thread(target=self.capture, daemon=True),
                        Thread(target=self.process, daemon=True)]
        for worker in self.workers:
            worker.start()

    def capture(self):
        cap = self.cap
        try:
            import cv2
            if not cap.isOpened():
                raise IOError('Check camera number and macOS Camera permission.')
            for prop, value in [(3, 640), (4, 480), (5, 30)]:
                cap.set(prop, value)
            while not self.done.is_set():
                ok, frame = cap.read()
                if not ok:
                    raise IOError('Camera disconnected or busy. Restart camera.')
                self.frame = monotonic(), frame
                self.ready.set()
        except Exception as exc:
            self.error = str(exc)
            self.done.set()
        finally:
            if cap is not None:
                cap.release()

    def process(self):
        try:
            import cv2
            import mediapipe as mp
            with tracker() as detector:
                stamp = -1
                while not self.done.is_set():
                    if not self.ready.wait(.1):
                        continue
                    self.ready.clear()
                    item = self.frame
                    if item is None or int(item[0]*1000) <= stamp:
                        continue
                    t, frame = item
                    stamp = int(t*1000)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                    faces = detector.detect_for_video(image, stamp).face_landmarks
                    h, w = rgb.shape[:2]
                    ratio = openness(faces[0], w, h) if faces else None
                    self.result = t, ratio, rgb, faces[0] if faces else None
                    self.notify()
        except Exception as exc:
            self.error = str(exc)
            self.done.set()

    def stop(self):
        self.done.set()
        for worker in self.workers:
            worker.join(timeout=1)
