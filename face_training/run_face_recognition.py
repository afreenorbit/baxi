"""BAXI face recognition - USE the trained model (no training).

Recognises every face in the picture at once. Each known person (Abhishek, Afreen,
Akshay) is named at most once; anyone else is labelled Unknown (red box). So three
of you plus a stranger shows: Abhishek, Afreen, Akshay + 1 unknown.

Easiest: set MODE / IMAGE_PATHS below and press Run (top right in VS Code).
Or from a terminal (with the .venv python):
    python run_face_recognition.py                         # live laptop webcam
    python run_face_recognition.py --source pi             # live Pi camera via the BAXI server
    python run_face_recognition.py --image test_photos/test_1.jpeg group.jpg some_folder
Live window keys: q / Esc quit, s save a snapshot.
"""
import argparse
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / "laptop"))

import cv2  # noqa: E402

import face_id  # noqa: E402

# ------------------------------------------------ settings for the Run button ---
MODE = "live"                              # "live" (camera) or "image"
IMAGE_PATHS = [BASE / "test_photos" / "test_1.jpeg", BASE / "test_photos" / "test_2.jpeg"]   # used when MODE = "image"
CAMERA = "0"                               # "0" laptop webcam, "1" USB webcam, "pi" = Pi camera
CAMERA_SIZE = (1280, 720)                  # bigger = small/far faces found better, a bit slower
THRESHOLD = None                           # None = trained value; e.g. 0.45 = fewer Unknowns
RESULTS_DIR = BASE / "results"             # annotated images are saved here
# ---------------------------------------------------------------------------------


def show_images(results):
    for path, faces in results.items():
        img = face_id.draw_results(cv2.imread(path), faces)
        text = face_id.summary(faces)
        cv2.putText(img, text, (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(img, text, (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 0), 2, cv2.LINE_AA)
        scale = min(1.0, 900 / max(img.shape[:2]))
        title = "{} (any key = next, q = quit)".format(Path(path).name)
        cv2.imshow(title, cv2.resize(img, None, fx=scale, fy=scale))
        key = cv2.waitKey(0) & 0xFF
        cv2.destroyWindow(title)
        if key in (ord("q"), 27):
            break
    cv2.destroyAllWindows()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--image", nargs="+", help="classify these images/folders (all faces in each)")
    p.add_argument("--source", default=None, help="live camera: 0, 1, 'pi' or an MJPEG url")
    p.add_argument("--pi-host", default="baxi.local", help="Pi hostname/IP for --source pi")
    p.add_argument("--threshold", type=float, default=THRESHOLD,
                   help="similarity needed to name a face (higher = stricter)")
    p.add_argument("--det-width", type=int, default=640,
                   help="detection width; 640 finds small faces in groups, 320 is faster")
    p.add_argument("--max-faces", type=int, default=20, help="most faces handled per frame")
    p.add_argument("--every", type=int, default=1, help="recognise every Nth frame (2 = faster)")
    p.add_argument("--no-window", action="store_true", help="print results only")
    args = p.parse_args()

    engine = face_id.FaceID(face_id.DEFAULT_MODEL_DIR, det_width=args.det_width,
                            sim_threshold=args.threshold)
    if args.max_faces != 20:
        identify = engine.identify
        engine.identify = lambda bgr: identify(bgr, max_faces=args.max_faces)
    print("Known people:", ", ".join(engine.names), "| everyone else -> Unknown",
          "| similarity threshold {:.3f}".format(engine.sim_threshold))

    images = args.image or ([str(p) for p in IMAGE_PATHS] if MODE == "image" and not args.source else None)
    if images:
        results = face_id.identify_images(engine, images, RESULTS_DIR)
        print("Annotated copies saved in", RESULTS_DIR)
        if not args.no_window:
            show_images(results)
        return

    spec = args.source or CAMERA
    if spec == "pi":
        spec = "http://{}:5000/camera.mjpg".format(args.pi_host)
        print("Reading the Pi camera from", spec, "(BAXI server must be running)")
    source = face_id.open_source(spec, CAMERA_SIZE)
    try:
        face_id.run_live(engine, source, show=not args.no_window, every=args.every,
                         snapshot_dir=str(BASE))
    finally:
        source.close()


if __name__ == "__main__":
    main()
