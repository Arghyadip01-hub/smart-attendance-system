"""Register a student by capturing face images from the webcam."""
from pathlib import Path
import re
import cv2
from database import init_db, add_student

ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = ROOT / "dataset"
NUM_IMAGES = 10


def capture_faces(name: str, camera_index: int = 0):
    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    if not safe_name:
        raise ValueError("Enter a valid name containing letters or numbers.")

    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    person_dir = DATASET_DIR / safe_name
    person_dir.mkdir(parents=True, exist_ok=True)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(cascade_path)
    if detector.empty():
        raise RuntimeError("OpenCV face detector could not be loaded.")

    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        raise RuntimeError("Cannot open webcam. Close other camera apps and check camera permission.")

    count = 0
    try:
        print("Face the camera. Press Q to stop; capture starts when a face is detected.")
        while count < NUM_IMAGES:
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("Could not read a frame from the webcam.")
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80))
            if len(faces) == 1:
                x, y, w, h = faces[0]
                face = frame[y:y+h, x:x+w]
                # Save full frame: face_recognition needs context around the face.
                count += 1
                cv2.imwrite(str(person_dir / f"{count:02d}.jpg"), frame)
                cv2.rectangle(frame, (x, y), (x+w, y+h), (40, 190, 90), 2)
                cv2.putText(frame, f"Captured {count}/{NUM_IMAGES}", (x, max(25, y-10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (40, 190, 90), 2)
            elif len(faces) > 1:
                cv2.putText(frame, "Only one person should be in frame", (15, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2)
            else:
                cv2.putText(frame, "Look at the camera", (15, 30), cv2.FONT_HERSHEY_SIMPLEX,
                            0.65, (0, 200, 255), 2)
            cv2.imshow("Student Registration - Q to quit", frame)
            if cv2.waitKey(700) & 0xFF == ord("q"):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    if count:
        add_student(safe_name)
        print(f"Saved {count} images for {safe_name} in {person_dir}")
        print("Next: run python src/encode_faces.py")
    else:
        print("No images captured. Try again in good lighting.")


if __name__ == "__main__":
    init_db()
    student_name = input("Enter student's full name: ").strip()
    if student_name:
        capture_faces(student_name)
    else:
        print("Name cannot be empty.")
