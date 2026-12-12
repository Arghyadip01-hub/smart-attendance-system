"""Create face encodings from images in dataset/<student>/ and save them."""
from pathlib import Path
import pickle
import face_recognition

ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = ROOT / "dataset"
ENCODINGS_DIR = ROOT / "encodings"
ENCODINGS_PATH = ENCODINGS_DIR / "encodings.pickle"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def encode_dataset():
    if not DATASET_DIR.exists():
        raise RuntimeError("dataset/ does not exist. Register a student first.")
    known_encodings, known_names = [], []
    for person_dir in sorted(p for p in DATASET_DIR.iterdir() if p.is_dir()):
        image_files = sorted(p for p in person_dir.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
        for image_path in image_files:
            try:
                image = face_recognition.load_image_file(str(image_path))
                locations = face_recognition.face_locations(image, model="hog")
                encodings = face_recognition.face_encodings(image, locations)
                if len(encodings) != 1:
                    print(f"Skipping {image_path.name}: expected 1 face, found {len(encodings)}")
                    continue
                known_encodings.append(encodings[0])
                known_names.append(person_dir.name)
            except Exception as exc:
                print(f"Skipping unreadable image {image_path}: {exc}")
        print(f"Processed {person_dir.name}: {len([n for n in known_names if n == person_dir.name])} usable images")

    if not known_encodings:
        raise RuntimeError("No usable faces found. Capture clear, front-facing images and retry.")
    ENCODINGS_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = ENCODINGS_PATH.with_suffix(".tmp")
    with temp_path.open("wb") as file:
        pickle.dump({"encodings": known_encodings, "names": known_names}, file)
    temp_path.replace(ENCODINGS_PATH)
    print(f"Training complete: {len(known_encodings)} encodings saved to {ENCODINGS_PATH}")


if __name__ == "__main__":
    encode_dataset()
