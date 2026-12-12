"""Run webcam face recognition and record attendance."""
from pathlib import Path
import pickle
import cv2
import face_recognition
import numpy as np
from database import init_db, mark_attendance

ROOT = Path(__file__).resolve().parents[1]
ENCODINGS_PATH = ROOT / "encodings" / "encodings.pickle"
TOLERANCE = 0.48
PROCESS_SCALE = 0.25


def load_encodings():
    if not ENCODINGS_PATH.exists():
        raise RuntimeError("No trained model found. Run python src/encode_faces.py first.")
    with ENCODINGS_PATH.open("rb") as file:
        data = pickle.load(file)
    if not data.get("encodings") or len(data.get("encodings", [])) != len(data.get("names", [])):
        raise RuntimeError("The encoding file is empty or invalid. Retrain the model.")
    return data["encodings"], data["names"]


def run_recognition(camera_index=0):
    known_encodings, known_names = load_encodings()
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        raise RuntimeError("Cannot open webcam. Check camera permission or camera index.")
    already_checked = set()
    print("Live recognition started. Press Q to quit.")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Warning: webcam frame could not be read.")
                break
            small = cv2.resize(frame, (0, 0), fx=PROCESS_SCALE, fy=PROCESS_SCALE)
            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            locations = face_recognition.face_locations(rgb, model="hog")
            encodings = face_recognition.face_encodings(rgb, locations)
            for (top, right, bottom, left), encoding in zip(locations, encodings):
                distances = face_recognition.face_distance(known_encodings, encoding)
                name = "Unknown"
                if len(distances):
                    best = int(np.argmin(distances))
                    if distances[best] <= TOLERANCE:
                        name = known_names[best]
                        if name not in already_checked:
                            inserted = mark_attendance(name)
                            already_checked.add(name)
                            print(f"Attendance marked: {name}" if inserted else f"Already marked today: {name}")
                scale = int(round(1 / PROCESS_SCALE))
                top, right, bottom, left = [v * scale for v in (top, right, bottom, left)]
                color = (40, 190, 90) if name != "Unknown" else (30, 30, 220)
                cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
                cv2.rectangle(frame, (left, bottom - 30), (right, bottom), color, cv2.FILLED)
                cv2.putText(frame, name.replace("_", " "), (left + 6, bottom - 8),
                            cv2.FONT_HERSHEY_DUPLEX, 0.6, (255, 255, 255), 1)
            cv2.imshow("Smart Attendance - Q to quit", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    init_db()
    try:
        run_recognition()
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
