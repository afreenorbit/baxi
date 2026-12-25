"""BAXI face identification engine, shared by the training notebook, the laptop and the Pi.

Pipeline:  YuNet face detector  ->  SFace 128-number face embedding  ->  trained
classifier (logistic regression) + a similarity check against each person's
gallery, so a stranger becomes "Unknown" instead of being forced into a name.

Only OpenCV (4.8 or newer) and NumPy are needed: no TensorFlow / PyTorch, so it
runs in real time on a Raspberry Pi 5 CPU.

The model folder (default: face_models/ next to this file) must contain:
    face_detection_yunet_2023mar.onnx     face detector   (training notebook)
    face_recognition_sface_2021dec.onnx   face embedder   (training notebook)
    baxi_face_model.npz                   trained people  (training notebook)
"""
from __future__ import annotations

import collections
import json
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL_DIR = HERE / "face_models"
DETECTOR_FILE = "face_detection_yunet_2023mar.onnx"
RECOGNIZER_FILE = "face_recognition_sface_2021dec.onnx"
MODEL_FILE = "baxi_face_model.npz"
DETECTOR_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/"
                "face_detection_yunet/" + DETECTOR_FILE)
RECOGNIZER_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/"
                  "face_recognition_sface/" + RECOGNIZER_FILE)
UNKNOWN = "Unknown"


def require_opencv():
    """YuNet 2023mar needs OpenCV 4.8+. Raise a clear message otherwise."""
    major, minor = (int(part) for part in cv2.__version__.split(".")[:2])
    if (major, minor) < (4, 8):
        raise RuntimeError(
            "OpenCV {} is too old for the face models (need 4.8+). On the Pi run:\n"
            "  ~/baxi-venv/bin/pip install --no-deps 'opencv-python-headless>=4.8'\n"
            "On the laptop run:  pip install --upgrade opencv-python".format(cv2.__version__))


# ---------------------------------------------------------------- engine ----
class FaceEngine:
    """Face detection + embedding (no trained people needed). Used for training."""

    def __init__(self, model_dir=DEFAULT_MODEL_DIR, det_width=320, det_score=0.75,
                 min_face=36):
        require_opencv()
        model_dir = Path(model_dir)
        det_path, rec_path = model_dir / DETECTOR_FILE, model_dir / RECOGNIZER_FILE
        for path in (det_path, rec_path):
            if not path.is_file():
                raise FileNotFoundError(
                    "Missing {}. Run BAXI_Face_Recognition_Training.ipynb (it fills face_models/) or copy face_models/ next to this "
                    "script or pass --model-dir.".format(path))
        self.det_width = det_width  # frames are shrunk to this width for detection
        self.min_face = min_face    # ignore faces smaller than this (pixels, original frame)
        self.detector = cv2.FaceDetectorYN.create(str(det_path), "", (320, 320),
                                                  det_score, 0.3, 50)
        self.recognizer = cv2.FaceRecognizerSF.create(str(rec_path), "")

    def detect(self, bgr):
        """Return an (n, 15) array of faces, biggest first, in original-frame pixels.

        Columns: x, y, w, h, 5 landmark (x, y) pairs, detector score.
        """
        h, w = bgr.shape[:2]
        scale = min(1.0, self.det_width / float(w)) if self.det_width else 1.0
        small = bgr if scale >= 1.0 else cv2.resize(
            bgr, (max(1, round(w * scale)), max(1, round(h * scale))),
            interpolation=cv2.INTER_AREA)
        self.detector.setInputSize((small.shape[1], small.shape[0]))
        _, faces = self.detector.detect(small)
        if faces is None or len(faces) == 0:
            return np.zeros((0, 15), np.float32)
        faces = faces.copy()
        faces[:, :14] /= scale
        faces = faces[(faces[:, 2] >= self.min_face) & (faces[:, 3] >= self.min_face)]
        return faces[np.argsort(-(faces[:, 2] * faces[:, 3]))]

    def embed(self, bgr, face):
        """Align the face using its landmarks and return a unit-length 128-d vector."""
        aligned = self.recognizer.alignCrop(bgr, face)
        feature = self.recognizer.feature(aligned).reshape(-1).astype(np.float32)
        return feature / (np.linalg.norm(feature) + 1e-9)


def score_embedding(emb, W, b, galleries, knn_k):
    """Classifier decision for one embedding -> (best class, probability, similarity).

    probability: softmax of the logistic-regression scores.
    similarity:  mean cosine similarity to the best class's knn_k closest gallery
                 faces - low for strangers, so it is used for "Unknown".
    """
    logits = W @ emb + b
    prob = np.exp(logits - logits.max())
    prob /= prob.sum()
    best = int(prob.argmax())
    sims = galleries[best] @ emb
    k = min(knn_k, sims.size)
    sim = float(np.sort(sims)[-k:].mean()) if k else 0.0
    return best, float(prob[best]), sim


class FaceID(FaceEngine):
    """Detect + recognise the people trained in the training notebook."""

    def __init__(self, model_dir=DEFAULT_MODEL_DIR, det_width=320, det_score=0.75,
                 min_face=36, sim_threshold=None, prob_threshold=None):
        super().__init__(model_dir, det_width, det_score, min_face)
        path = Path(model_dir) / MODEL_FILE
        if not path.is_file():
            raise FileNotFoundError("Missing {} - run BAXI_Face_Recognition_Training.ipynb.".format(path))
        data = np.load(path, allow_pickle=False)
        self.names = [str(name) for name in data["names"]]
        self.gallery = data["gallery"].astype(np.float32)
        self.gallery_labels = data["gallery_labels"].astype(np.int64)
        self.W = data["W"].astype(np.float32)
        self.b = data["b"].astype(np.float32)
        self.knn_k = int(data["knn_k"])
        self.sim_threshold = float(data["sim_threshold"] if sim_threshold is None else sim_threshold)
        self.prob_threshold = float(data["prob_threshold"] if prob_threshold is None else prob_threshold)
        self._galleries = [self.gallery[self.gallery_labels == i] for i in range(len(self.names))]

    def classify(self, emb):
        """Return (name or Unknown, probability, similarity, best guess)."""
        best, prob, sim = score_embedding(emb, self.W, self.b, self._galleries, self.knn_k)
        accepted = prob >= self.prob_threshold and sim >= self.sim_threshold
        return (self.names[best] if accepted else UNKNOWN), prob, sim, self.names[best]

    def identify(self, bgr, max_faces=20, unique=True):
        """Detect and recognise every face (up to max_faces). Returns a list of dicts,
        left-to-right. With unique=True one person's name is given to at most one face."""
        results = []
        for face in self.detect(bgr)[:max_faces]:
            name, prob, sim, guess = self.classify(self.embed(bgr, face))
            results.append({"box": [int(v) for v in face[:4]], "name": name, "prob": prob,
                            "sim": sim, "guess": guess, "score": float(face[14])})
        results.sort(key=lambda r: r["box"][0])
        return make_unique(results) if unique else results


def make_unique(results):
    """A person can only be in one place: if several faces got the same name, the
    best-matching face keeps it and the others become Unknown (e.g. a look-alike
    stranger standing next to the real person)."""
    best = {}
    for r in results:
        if r["name"] != UNKNOWN and (r["name"] not in best or r["sim"] > best[r["name"]]["sim"]):
            best[r["name"]] = r
    for r in results:
        if r["name"] != UNKNOWN and best[r["name"]] is not r:
            r["name"] = UNKNOWN
    return results


def summary(results):
    """'4 faces: Abhishek, Afreen, Akshay + 1 unknown'"""
    if not results:
        return "no face"
    known = [r["name"] for r in results if r["name"] != UNKNOWN]
    unknown = len(results) - len(known)
    text = "{} face{}: ".format(len(results), "" if len(results) == 1 else "s")
    text += ", ".join(known) if known else ""
    if unknown:
        text += (" + " if known else "") + "{} unknown".format(unknown)
    return text


def draw_results(bgr, results, show_scores=True):
    """Draw boxes and names on the frame (in place) and return it."""
    for r in results:
        x, y, w, h = r["box"]
        colour = (0, 0, 255) if r["name"] == UNKNOWN else (0, 200, 0)
        label = r["name"]
        if show_scores:
            label += " {:.0f}% s{:.2f}".format(100 * r["prob"], r["sim"])
        cv2.rectangle(bgr, (x, y), (x + w, y + h), colour, 2)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        top = max(0, y - th - 10)
        cv2.rectangle(bgr, (x, top), (x + tw + 8, top + th + 10), colour, -1)
        cv2.putText(bgr, label, (x + 4, top + th + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (255, 255, 255), 2, cv2.LINE_AA)
    return bgr


class Smoother:
    """Majority vote over the last few frames so a name doesn't flicker."""

    def __init__(self, window=7, forget_after=1.0):
        self.window, self.forget_after, self.tracks = window, forget_after, []

    def update(self, results, now=None):
        now = time.monotonic() if now is None else now
        self.tracks = [t for t in self.tracks if now - t["seen"] <= self.forget_after]
        free = list(self.tracks)
        for r in results:
            x, y, w, h = r["box"]
            cx, cy = x + w / 2, y + h / 2
            track = min(free, default=None,
                        key=lambda t: (t["cx"] - cx) ** 2 + (t["cy"] - cy) ** 2)
            if track is None or abs(track["cx"] - cx) + abs(track["cy"] - cy) > 0.8 * max(w, h):
                track = {"votes": collections.deque(maxlen=self.window)}
                self.tracks.append(track)
            else:
                free.remove(track)
            track.update(cx=cx, cy=cy, seen=now)
            track["votes"].append(r["name"])
            counts = collections.Counter(track["votes"])
            top = max(counts.values())
            # tie -> most recent of the tied names
            r["name"] = next(n for n in reversed(track["votes"]) if counts[n] == top)
        return make_unique(results)


# ----------------------------------------------------------- frame sources ---
class _LatestFrame:
    """Keeps only the newest frame from a background reader (no growing lag)."""

    def __init__(self):
        self._cond = threading.Condition()
        self._frame, self._count, self._taken, self.error = None, 0, 0, None
        self.running = True

    def _put(self, frame):
        with self._cond:
            self._frame, self._count = frame, self._count + 1
            self._cond.notify_all()

    def read(self, timeout=3.0):
        """Return the next new frame (BGR) or None on timeout / closed source."""
        with self._cond:
            self._cond.wait_for(lambda: self._count != self._taken or not self.running, timeout)
            if self._count == self._taken:
                return None
            self._taken = self._count
            return self._frame

    def close(self):
        self.running = False
        with self._cond:
            self._cond.notify_all()


class OpenCVCamera(_LatestFrame):
    """USB / laptop webcam by index."""

    def __init__(self, index=0, size=(640, 480)):
        super().__init__()
        backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
        self.cap = cv2.VideoCapture(index, backend)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError("Cannot open camera index {}".format(index))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.running:
            ok, frame = self.cap.read()
            if not ok:
                self.error = "camera read failed"
                time.sleep(0.1)
                continue
            self._put(frame)
        self.cap.release()


class MjpegUrlCamera(_LatestFrame):
    """An MJPEG http stream, e.g. the BAXI server's http://PI:5000/camera.mjpg."""

    def __init__(self, url):
        super().__init__()
        self.url = url
        threading.Thread(target=self._loop, daemon=True).start()

