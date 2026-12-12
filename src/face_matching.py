"""Face encoding and comparison helpers used by the dashboard."""
from io import BytesIO
import math


MATCH_TOLERANCE = 0.48


def encode_single_face(image_bytes: bytes) -> list[float]:
    try:
        import face_recognition
    except ImportError as exc:
        raise RuntimeError(
            "Face recognition is unavailable. Install the project requirements, "
            "including dlib and its Windows C++ build tools."
        ) from exc

    try:
        image = face_recognition.load_image_file(BytesIO(image_bytes))
    except (OSError, ValueError) as exc:
        raise ValueError("That image could not be read. Upload a JPG or PNG image.") from exc
    locations = face_recognition.face_locations(image, model="hog")
    encodings = face_recognition.face_encodings(image, locations)
    if len(encodings) != 1:
        raise ValueError("The image must contain exactly one clear, visible face.")
    return [float(value) for value in encodings[0]]


def faces_match(known_encoding: list[float], candidate_encoding: list[float]) -> bool:
    if len(known_encoding) != 128 or len(candidate_encoding) != 128:
        return False
    distance = math.sqrt(sum((known - candidate) ** 2 for known, candidate in zip(
        known_encoding, candidate_encoding
    )))
    return distance <= MATCH_TOLERANCE
