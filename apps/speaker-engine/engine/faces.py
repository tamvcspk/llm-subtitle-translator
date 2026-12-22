"""The real face reader: MediaPipe finds faces and the opening of their mouths, ArcFace (ONNX, CPU) tells how a face looks.

It follows the pass of the spike of 2026-12-17 (P21-NOTES section 11): one sequential read of the video, a few frames per cue,
faces followed through the frames of a cue by overlap, the mouth measured on the inner lips, a face embedded by ArcFace
``w600k_r50`` after being aligned on five landmarks. Needs ``opencv``, ``numpy``, ``mediapipe`` and ``onnxruntime`` in the image
and two model files the user puts in ``SPEAKER_FACE_DIR`` (default ``/models/faces``): ``face_landmarker.task`` and
``w600k_r50.onnx``. The engine never downloads them. Nothing here is imported until the first analysis that has a cast, so
``status`` answers on a machine without them.

Like ``diarizer.py`` this is the part the unit tests do not run: they test ``naming.py`` and the engine over a fake reader.
"""

from __future__ import annotations

import os
import threading
import urllib.request
from collections.abc import Sequence
from typing import Any

from .analysis import Cue
from .naming import Track

FPS = 6.0  # frames per second of a cue that are looked at
MAX_FRAMES_PER_CUE = 18
WIDTH = 1280  # frames are scaled to this width before MediaPipe sees them
EMBEDDINGS_PER_TRACK = 4
MIN_FACE_HEIGHT = 56  # pixels at WIDTH: a smaller face is followed but not embedded
MIN_TRACK_FRAMES = 2
OVERLAP = 0.25  # how much two boxes must overlap to be the same face in the next frame of a cue
PHOTO_MIN_WIDTH = 640
PHOTO_LIMIT = 3 * 1024 * 1024
PHOTO_TIMEOUT = 15.0
SETTINGS_VERSION = 2  # bumped when the pass changes what it answers (2: a picture of each voted face)
PICTURE_HEIGHT = 128  # pixels of the picture kept of a face, for the admin to recognise who it is
PICTURE_MARGIN = 0.25  # of the face box, around it
LANDMARKER = "face_landmarker.task"
RECOGNIZER = "w600k_r50.onnx"
# Where the five alignment points of ArcFace go in the 112 x 112 crop: eyes, nose, mouth corners.
ARCFACE = ((38.2946, 51.6963), (73.5318, 51.5014), (56.0252, 71.7366), (41.5493, 92.3655), (70.7299, 92.2041))

MODEL_NOTE = (
    "Put face_landmarker.task (MediaPipe) and w600k_r50.onnx (InsightFace buffalo_l) in the faces folder to let the engine "
    "recognise faces; without them it only separates voices."
)


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class MediapipeFaces:
    def __init__(self, face_dir: str) -> None:
        self.face_dir = face_dir
        self._landmarker = None
        self._recognizer = None
        self._lock = threading.Lock()

    # -- what the engine asks first -------------------------------------------------------------------------------------------
    def availability(self) -> tuple[bool, str]:
        """``(usable, reason)``: the two model files are there and the libraries import."""
        missing = [n for n in (LANDMARKER, RECOGNIZER) if not os.path.isfile(os.path.join(self.face_dir, n))]
        if missing:
            return False, f"Missing in {self.face_dir}: {', '.join(missing)}. {MODEL_NOTE}"
        try:
            import cv2  # noqa: F401
            import mediapipe  # noqa: F401
            import numpy  # noqa: F401
            import onnxruntime  # noqa: F401
        except ImportError as exc:
            return False, f"A required library is missing in the engine image: {exc.name}."
        return True, ""

    def version(self) -> str:
        return f"faces{SETTINGS_VERSION}"

    # -- models -----------------------------------------------------------------------------------------------------------------
    def _load(self):
        with self._lock:
            if self._landmarker is None:
                import mediapipe as mp  # noqa: F401
                import onnxruntime as ort
                from mediapipe.tasks import python as mpp
                from mediapipe.tasks.python import vision

                self._recognizer = ort.InferenceSession(
                    os.path.join(self.face_dir, RECOGNIZER), providers=["CPUExecutionProvider"],
                )
                self._landmarker = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                    base_options=mpp.BaseOptions(model_asset_path=os.path.join(self.face_dir, LANDMARKER)),
                    running_mode=vision.RunningMode.IMAGE, num_faces=6,
                    min_face_detection_confidence=0.4, min_face_presence_confidence=0.4,
                ))
            return self._landmarker, self._recognizer

    def _detect(self, bgr: Any) -> list[dict[str, Any]]:
        import cv2
        import mediapipe as mp
        import numpy as np

        landmarker, _ = self._load()
        height, width = bgr.shape[:2]
        result = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))
        faces = []
        for points in result.face_landmarks:
            p = np.array([[pt.x * width, pt.y * height] for pt in points], dtype=np.float32)
            x0, y0 = p.min(0)
            x1, y1 = p.max(0)
            face_height = float(np.linalg.norm(p[10] - p[152])) + 1e-6
            opening = float(np.linalg.norm(p[13] - p[14])) / face_height  # inner lips, relative to the face
            five = np.array([p[[33, 133]].mean(0), p[[362, 263]].mean(0), p[1], p[61], p[291]], dtype=np.float32)
            faces.append({"box": (float(x0), float(y0), float(x1), float(y1)), "opening": opening, "five": five, "height": face_height})
        return faces

    def _embed(self, bgr: Any, five: Any) -> Any:
        import cv2
        import numpy as np

        _, recognizer = self._load()
        matrix, _ = cv2.estimateAffinePartial2D(five, np.array(ARCFACE, dtype=np.float32), method=cv2.LMEDS)
        if matrix is None:
            return None
        crop = cv2.warpAffine(bgr, matrix, (112, 112), borderValue=0.0)
        blob = cv2.dnn.blobFromImage(crop, 1.0 / 127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
        vector = recognizer.run(None, {recognizer.get_inputs()[0].name: blob})[0][0]
        return vector / (np.linalg.norm(vector) + 1e-9)

    # -- the cast ---------------------------------------------------------------------------------------------------------------
    def people(self, photos: Sequence[tuple[str, str]]) -> dict[str, list[tuple[float, ...]]]:
        """``{name: [embedding of each photo]}`` for ``(name, photo url)``. A photo that cannot be fetched, or has no face, is
        left out; a name with no photo left is not in the answer."""
        import cv2
        import numpy as np

        people: dict[str, list[tuple[float, ...]]] = {}
        for name, url in photos:
            data = _fetch(url)
            if data is None:
                continue
            image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                continue
            if image.shape[1] < PHOTO_MIN_WIDTH:
                scale = PHOTO_MIN_WIDTH / image.shape[1]
                image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            faces = self._detect(image)
            if not faces:
                continue
            face = max(faces, key=lambda f: f["height"])
            vector = self._embed(image, face["five"])
            if vector is not None:
                people.setdefault(name, []).append(tuple(float(v) for v in vector))
        return people

    # -- the video --------------------------------------------------------------------------------------------------------------
    def watch(self, media_path: str, cues: Sequence[Cue]) -> dict[int, list[Track]]:
        """One sequential pass over the video: for every cue some frames are read, the faces in them followed and measured."""
        import cv2
        import numpy as np

        capture = cv2.VideoCapture(media_path)
        try:
            fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
            plan: dict[int, list[tuple[int, float]]] = {}
            for cue in cues:
                length = cue.end - cue.start
                frames = int(min(MAX_FRAMES_PER_CUE, max(2, round(length * FPS))))
                for k in range(frames):
                    moment = cue.start + length * (k + 0.5) / frames
                    plan.setdefault(int(round(moment * fps)), []).append((cue.n, moment))
            state: dict[int, list[dict[str, Any]]] = {}
            last = max(plan, default=-1)
            index = 0
            while index <= last and capture.grab():
                if index in plan:
                    ok, frame = capture.retrieve()
                    if ok:
                        self._look(frame, plan[index], state, cv2, np)
                index += 1
        finally:
            capture.release()
        tracks: dict[int, list[Track]] = {}
        for n, found in state.items():
            kept = []
            for t in found:
                if len(t["opening"]) < MIN_TRACK_FRAMES:
                    continue
                vector = None
                if t["embeddings"]:
                    mean = np.mean(t["embeddings"], 0)
                    vector = tuple(float(v) for v in mean / (np.linalg.norm(mean) + 1e-9))
                height, picture = t["picture"]
                kept.append(Track(tuple(t["opening"]), vector, picture, height))
            tracks[n] = kept
        return tracks

    def _look(self, frame: Any, moments: list[tuple[int, float]], state: dict[int, list[dict[str, Any]]], cv2: Any, np: Any) -> None:
        scale = WIDTH / frame.shape[1]
        small = cv2.resize(frame, (WIDTH, int(frame.shape[0] * scale)), interpolation=cv2.INTER_AREA)
        faces = self._detect(small)
        embedded: dict[int, Any] = {}
        for n, _ in moments:
            tracks = state.setdefault(n, [])
            taken: set[int] = set()
            for face_index, face in enumerate(faces):
                best, match = OVERLAP, None
                for track_index, track in enumerate(tracks):
                    if track_index in taken:
                        continue
                    overlap = _iou(track["box"], face["box"])
                    if overlap > best:
                        best, match = overlap, track_index
                if match is None:
                    tracks.append({"opening": [], "embeddings": [], "box": face["box"], "picture": (0.0, None)})
                    match = len(tracks) - 1
                taken.add(match)
                track = tracks[match]
                track["box"] = face["box"]
                track["opening"].append(round(face["opening"], 4))
                if len(track["embeddings"]) < EMBEDDINGS_PER_TRACK and face["height"] >= MIN_FACE_HEIGHT and len(track["opening"]) % 2 == 1:
                    if face_index not in embedded:
                        embedded[face_index] = self._embed(small, face["five"])
                    if embedded[face_index] is not None:
                        track["embeddings"].append(embedded[face_index])
                        if face["height"] > track["picture"][0]:
                            track["picture"] = (face["height"], _picture(small, face["box"], cv2))


def _picture(bgr: Any, box: tuple[float, float, float, float], cv2: Any) -> bytes | None:
    """The face with a little around it, ``PICTURE_HEIGHT`` pixels high, as a JPEG."""
    x0, y0, x1, y1 = box
    dx, dy = (x1 - x0) * PICTURE_MARGIN, (y1 - y0) * PICTURE_MARGIN
    crop = bgr[max(0, int(y0 - dy)):int(y1 + dy), max(0, int(x0 - dx)):int(x1 + dx)]
    if crop.size == 0:
        return None
    scale = PICTURE_HEIGHT / crop.shape[0]
    crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return data.tobytes() if ok else None


def _fetch(url: str) -> bytes | None:
    """A picture of at most ``PHOTO_LIMIT`` bytes, or None when it cannot be had."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "speaker-engine"})
        with urllib.request.urlopen(request, timeout=PHOTO_TIMEOUT) as response:  # noqa: S310 - url is checked by ``photo_allowed``
            data = response.read(PHOTO_LIMIT + 1)
    except Exception:  # noqa: BLE001 - a photo that is not there is one person less to recognise, not an error
        return None
    return data if 0 < len(data) <= PHOTO_LIMIT else None


def reader_from_environment() -> MediapipeFaces:
    return MediapipeFaces(os.environ.get("SPEAKER_FACE_DIR", "/models/faces"))

