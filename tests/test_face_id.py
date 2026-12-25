"""Offline checks for the face engine (no camera and no trained models needed)."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "laptop"))
try:
    import face_id
except ImportError as error:  # OpenCV not installed in this environment
    face_id = None
    SKIP = "OpenCV missing: {}".format(error)
else:
    SKIP = ""


def unit(v):
    v = np.asarray(v, np.float32)
    return v / np.linalg.norm(v)


@unittest.skipIf(face_id is None, SKIP)
class ScoreTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.centres = [unit(rng.normal(size=128)) for _ in range(3)]
        self.galleries = [np.stack([unit(c + 0.03 * rng.normal(size=128)) for _ in range(5)])
                          for c in self.centres]
        self.W = np.stack(self.centres) * 10
        self.b = np.zeros(3, np.float32)

    def test_known_face_gets_its_class_and_high_similarity(self):
        best, prob, sim = face_id.score_embedding(self.centres[1], self.W, self.b, self.galleries, 3)
        self.assertEqual(best, 1)
        self.assertGreater(prob, 0.9)
        self.assertGreater(sim, 0.8)

    def test_stranger_has_low_similarity(self):
        stranger = unit(np.random.default_rng(9).normal(size=128))
        _, _, sim = face_id.score_embedding(stranger, self.W, self.b, self.galleries, 3)
        self.assertLess(sim, 0.4)


@unittest.skipIf(face_id is None, SKIP)
class SmootherTests(unittest.TestCase):
    def test_single_wrong_frame_does_not_flip_the_name(self):
        smoother = face_id.Smoother(window=5)
        box = [100, 100, 80, 80]
        for t, name in enumerate(["Afreen", "Afreen", "Akshay", "Afreen"]):
            out = smoother.update([{"box": list(box), "name": name}], now=t * 0.1)
        self.assertEqual(out[0]["name"], "Afreen")
        out = smoother.update([{"box": list(box), "name": "Akshay"}], now=0.4)
        self.assertEqual(out[0]["name"], "Afreen")

    def test_far_apart_faces_are_separate_tracks(self):
        smoother = face_id.Smoother()
        out = smoother.update([{"box": [0, 0, 50, 50], "name": "A"},
                               {"box": [400, 0, 50, 50], "name": "B"}], now=0)
        self.assertEqual([r["name"] for r in out], ["A", "B"])


@unittest.skipIf(face_id is None, SKIP)
class MultiFaceTests(unittest.TestCase):
    def test_same_name_twice_keeps_best_match_only(self):
        faces = [{"name": "Abhishek", "sim": 0.70}, {"name": "Afreen", "sim": 0.8},
                 {"name": "Abhishek", "sim": 0.95}, {"name": "Unknown", "sim": 0.2}]
        out = face_id.make_unique(faces)
        self.assertEqual([r["name"] for r in out], ["Unknown", "Afreen", "Abhishek", "Unknown"])
        self.assertEqual(face_id.summary(out), "4 faces: Afreen, Abhishek + 2 unknown")


@unittest.skipIf(face_id is None, SKIP)
class ModelFolderTests(unittest.TestCase):
    def test_missing_models_give_clear_error(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(FileNotFoundError) as ctx:
                face_id.FaceID(empty)
        self.assertIn("face_models", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
