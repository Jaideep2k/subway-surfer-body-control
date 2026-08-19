"""
tracker.py — tiny compatibility layer over MediaPipe's modern Tasks API.

New mediapipe versions (0.10.2x+) removed the classic `mp.solutions` API that
every tutorial uses. This module gives the scripts the same ergonomics
(Hands / FaceMesh / Pose with .process() returning .multi_hand_landmarks etc.)
while running on the Tasks API, so everything works on a current
`pip install mediapipe`.

Model files (.task) are downloaded once into ~/.mediapipe_models (few MB).
"""
import os
import urllib.request
from types import SimpleNamespace

import cv2
import numpy as np
import mediapipe as mp

# Older mediapipe (<=0.10.14) still ships the classic solutions API with
# bundled models — prefer it when available (no download needed at all).
_LEGACY = hasattr(mp, "solutions")
if not _LEGACY:
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python import vision

_MODEL_DIR = os.path.join(os.path.expanduser("~"), ".mediapipe_models")
_BASE = "https://storage.googleapis.com/mediapipe-models"
_MODELS = {
    "hand": ("hand_landmarker.task",
             f"{_BASE}/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"),
    "face": ("face_landmarker.task",
             f"{_BASE}/face_landmarker/face_landmarker/float16/latest/face_landmarker.task"),
    "pose": ("pose_landmarker_full.task",
             f"{_BASE}/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task"),
    "selfie_seg": ("selfie_segmenter.tflite",
                   f"{_BASE}/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite"),
}

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
]
POSE_CONNECTIONS = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (29, 31), (27, 31),
    (24, 26), (26, 28), (28, 30), (30, 32), (28, 32),
    (15, 17), (15, 19), (15, 21), (17, 19),
    (16, 18), (16, 20), (16, 22), (18, 20),
    (9, 10), (0, 9), (0, 10),
]


def _model_path(kind):
    fname, url = _MODELS[kind]
    os.makedirs(_MODEL_DIR, exist_ok=True)
    path = os.path.join(_MODEL_DIR, fname)
    if not os.path.exists(path):
        print(f"[tracker] downloading {fname} (one-time, a few MB)...")
        tmp = path + ".part"
        urllib.request.urlretrieve(url, tmp)
        os.replace(tmp, path)
        print("[tracker] done.")
    return path


class _Base:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        try:
            self._det.close()
        except Exception:
            pass
        return False

    def _ts(self):
        self._t += 33
        return self._t

    @staticmethod
    def _mpimg(rgb):
        return mp.Image(image_format=mp.ImageFormat.SRGB,
                        data=np.ascontiguousarray(rgb))


class Hands(_Base):
    def __init__(self, max_num_hands=1, min_detection_confidence=0.5,
                 min_tracking_confidence=0.5, **_):
        if _LEGACY:
            self._det = mp.solutions.hands.Hands(
                max_num_hands=max_num_hands,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence)
            return
        opts = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=_model_path("hand")),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_num_hands,
            min_hand_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence)
        self._det = vision.HandLandmarker.create_from_options(opts)
        self._t = 0

    def process(self, rgb):
        if _LEGACY:
            return self._det.process(rgb)
        res = self._det.detect_for_video(self._mpimg(rgb), self._ts())
        if not res.hand_landmarks:
            return SimpleNamespace(multi_hand_landmarks=None,
                                   multi_handedness=None)
        hands = [SimpleNamespace(landmark=h) for h in res.hand_landmarks]
        handed = [SimpleNamespace(classification=[SimpleNamespace(
            label=c[0].category_name, score=c[0].score)])
            for c in res.handedness]
        return SimpleNamespace(multi_hand_landmarks=hands,
                               multi_handedness=handed)


class FaceMesh(_Base):
    def __init__(self, max_num_faces=1, refine_landmarks=True,
                 min_detection_confidence=0.5, min_tracking_confidence=0.5, **_):
        if _LEGACY:
            self._det = mp.solutions.face_mesh.FaceMesh(
                max_num_faces=max_num_faces, refine_landmarks=True,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence)
            return
        opts = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=_model_path("face")),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=max_num_faces,
            min_face_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence)
        self._det = vision.FaceLandmarker.create_from_options(opts)
        self._t = 0

    def process(self, rgb):
        if _LEGACY:
            return self._det.process(rgb)
        res = self._det.detect_for_video(self._mpimg(rgb), self._ts())
        if not res.face_landmarks:
            return SimpleNamespace(multi_face_landmarks=None)
        faces = [SimpleNamespace(landmark=f) for f in res.face_landmarks]
        return SimpleNamespace(multi_face_landmarks=faces)


class Pose(_Base):
    def __init__(self, min_detection_confidence=0.5,
                 min_tracking_confidence=0.5, **_):
        if _LEGACY:
            self._det = mp.solutions.pose.Pose(
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence)
            return
        opts = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=_model_path("pose")),
            running_mode=vision.RunningMode.VIDEO,
            min_pose_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence)
        self._det = vision.PoseLandmarker.create_from_options(opts)
        self._t = 0

    def process(self, rgb):
        if _LEGACY:
            return self._det.process(rgb)
        res = self._det.detect_for_video(self._mpimg(rgb), self._ts())
        if not res.pose_landmarks:
            return SimpleNamespace(pose_landmarks=None)
        return SimpleNamespace(
            pose_landmarks=SimpleNamespace(landmark=res.pose_landmarks[0]))


class SelfieSegmentation(_Base):
    """Person/background mask. .process(rgb) -> .segmentation_mask
    (float32 HxW, ~1.0 where the person is), same as the legacy solution."""

    def __init__(self, model_selection=1, **_):
        if _LEGACY:
            self._det = mp.solutions.selfie_segmentation.SelfieSegmentation(
                model_selection=model_selection)
            return
        opts = vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=_model_path("selfie_seg")),
            running_mode=vision.RunningMode.VIDEO,
            output_category_mask=False,
            output_confidence_masks=True)
        self._det = vision.ImageSegmenter.create_from_options(opts)
        self._t = 0

    def process(self, rgb):
        if _LEGACY:
            return self._det.process(rgb)
        res = self._det.segment_for_video(self._mpimg(rgb), self._ts())
        masks = res.confidence_masks
        if not masks:
            return SimpleNamespace(segmentation_mask=None)
        # selfie_segmenter categories: 0 = background, 1 = person. When two
        # confidence masks are returned take the person one; a single mask is
        # already the foreground confidence.
        m = masks[1].numpy_view() if len(masks) > 1 else masks[0].numpy_view()
        return SimpleNamespace(segmentation_mask=np.array(m, dtype=np.float32))


# ---------- drawing helpers (replace mp.solutions.drawing_utils) ----------

def draw_hand(frame, hand, color=(80, 220, 255), joint_color=(255, 255, 255)):
    h, w = frame.shape[:2]
    pts = [(int(l.x * w), int(l.y * h)) for l in hand.landmark]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], color, 2, cv2.LINE_AA)
    for p in pts:
        cv2.circle(frame, p, 4, joint_color, -1, cv2.LINE_AA)


def draw_pose(frame, pose, color=(80, 220, 255), joint_color=(255, 255, 255)):
    h, w = frame.shape[:2]
    lm = pose.landmark
    pts = [(int(l.x * w), int(l.y * h)) for l in lm]
    def vis(i):
        v = getattr(lm[i], "visibility", None)
        return 1.0 if not v else v      # some APIs report 0.0 for "unknown"

    for a, b in POSE_CONNECTIONS:
        if vis(a) > 0.4 and vis(b) > 0.4:
            cv2.line(frame, pts[a], pts[b], color, 2, cv2.LINE_AA)
    for i, p in enumerate(pts):
        if vis(i) > 0.4 and i > 10:
            cv2.circle(frame, p, 4, joint_color, -1, cv2.LINE_AA)
