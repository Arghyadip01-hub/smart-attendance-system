"""Flask dashboard for attendance records and CSV export."""
from datetime import datetime, time
from pathlib import Path
import base64
import binascii
import re
import uuid

import pandas as pd
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    send_from_directory,
    url_for,
)

ROOT = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(ROOT / "src"))
from database import (
    add_student,
    decode_face_encoding,
    get_absent_students,
    get_all_attendance,
    get_all_students,
    get_attendance_by_date,
    get_student_by_name,
    get_today_count,
    init_db,
    mark_student_attendance,
)
from face_matching import encode_single_face, faces_match

app = Flask(__name__)
app.secret_key = "change-this-development-secret"
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
REPORTS_DIR = ROOT / "attendance_reports"
STUDENT_IMAGES_DIR = ROOT / "student_images"
ATTENDANCE_CUTOFF = time(23, 59)
STUDENT_CODE_PATTERN = re.compile(r"^[A-Z0-9]+(?:/[A-Z0-9]+){2,4}$")
MAX_IMAGE_BYTES = 7 * 1024 * 1024
init_db()


def _read_submitted_image() -> tuple[bytes, str]:
    upload = request.files.get("image")
    if upload and upload.filename:
        extension = Path(upload.filename).suffix.lower()
        if extension not in {".jpg", ".jpeg", ".png"}:
            raise ValueError("Choose a JPG or PNG photo.")
        image_bytes = upload.stream.read(MAX_IMAGE_BYTES + 1)
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise ValueError("The photo must be smaller than 7 MB.")
        if image_bytes:
            return image_bytes, ".jpg" if extension == ".jpeg" else extension

    image_data = request.form.get("image_data", "")
    if image_data:
        match = re.fullmatch(r"data:image/(jpeg|png);base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            raise ValueError("The camera photo must be a JPG or PNG image.")
        try:
            image_bytes = base64.b64decode(match.group(2), validate=True)
        except binascii.Error as exc:
            raise ValueError("The camera photo could not be read. Please take it again.") from exc
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise ValueError("The photo must be smaller than 7 MB.")
        return image_bytes, ".jpg" if match.group(1) == "jpeg" else ".png"

    raise ValueError("Upload a photo or take one with your camera.")


def _include_absent_records(date_str: str) -> bool:
    attendance_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    now = datetime.now()
    return attendance_date < now.date() or (
        attendance_date == now.date() and now.time() >= ATTENDANCE_CUTOFF
    )


def _records_for_date(date_str: str) -> list[dict]:
    records = get_attendance_by_date(date_str)
    if _include_absent_records(date_str):
        records.extend(get_absent_students(date_str))
    return records


@app.route("/")
def index():
    selected_date = request.args.get("date", "").strip()
    if selected_date:
        try:
            datetime.strptime(selected_date, "%Y-%m-%d")
            records = _records_for_date(selected_date)
        except ValueError:
            flash("Please select a valid date.", "warning")
            return redirect(url_for("index"))
    else:
        records = get_all_attendance()
        today = datetime.now().strftime("%Y-%m-%d")
        if _include_absent_records(today):
            records.extend(get_absent_students(today))
    students = get_all_students()
    today = datetime.now().strftime("%Y-%m-%d")
    return render_template(
        "index.html",
        records=records,
        students=students,
        selected_date=selected_date,
        total_students=len(students),
        total_present_today=get_today_count(),
        today=today,
        attendance_cutoff=ATTENDANCE_CUTOFF.strftime("%H:%M"),
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html", full_name="", student_code="")

    full_name = " ".join(request.form.get("full_name", "").split())
    student_code = request.form.get("student_code", "").strip().upper()
    if not full_name or len(full_name) > 120:
        flash("Enter the student's full name (up to 120 characters).", "warning")
        return render_template("register.html", full_name=full_name, student_code=student_code)
    if not STUDENT_CODE_PATTERN.fullmatch(student_code):
        flash("Enter a valid student code, such as BWU/BTA/23/357.", "warning")
        return render_template("register.html", full_name=full_name, student_code=student_code)

    try:
        image_bytes, extension = _read_submitted_image()
        face_encoding = encode_single_face(image_bytes)
    except (RuntimeError, ValueError) as exc:
        flash(str(exc), "warning")
        return render_template("register.html", full_name=full_name, student_code=student_code)

    image_filename = f"{uuid.uuid4().hex}{extension}"
    STUDENT_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    (STUDENT_IMAGES_DIR / image_filename).write_bytes(image_bytes)
    if not add_student(full_name, student_code, image_filename, face_encoding):
        (STUDENT_IMAGES_DIR / image_filename).unlink(missing_ok=True)
        flash("A student with that name or student code is already registered.", "warning")
        return render_template("register.html", full_name=full_name, student_code=student_code)

    flash(f"{full_name} is registered and ready for face-verified attendance.", "success")
    return redirect(url_for("index"))


@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    if request.method == "GET":
        return render_template("attendance.html", full_name="")

    full_name = " ".join(request.form.get("full_name", "").split())
    student = get_student_by_name(full_name) if full_name else None
    if student is None:
        flash("No registered student has that name. Register first, then try again.", "warning")
        return render_template("attendance.html", full_name=full_name)
    if not student["face_encoding"]:
        flash("This account has no saved face profile. Re-register it from the Register Student page.", "warning")
        return render_template("attendance.html", full_name=full_name)

    try:
        image_bytes, _ = _read_submitted_image()
        candidate_encoding = encode_single_face(image_bytes)
    except (RuntimeError, ValueError) as exc:
        flash(str(exc), "warning")
        return render_template("attendance.html", full_name=full_name)

    known_encoding = decode_face_encoding(student["face_encoding"])
    if not faces_match(known_encoding, candidate_encoding):
        flash("The face did not match this student. Attendance was not marked; please try again.", "warning")
        return render_template("attendance.html", full_name=full_name)

    if mark_student_attendance(student["id"]):
        flash(f"Present: attendance recorded for {student['name']}.", "success")
    else:
        flash(f"{student['name']} is already marked present today.", "info")
    return redirect(url_for("index"))


@app.route("/student-images/<filename>")
def student_image(filename):
    if not re.fullmatch(r"[a-f0-9]{32}\.(?:jpg|png)", filename):
        abort(404)
    return send_from_directory(STUDENT_IMAGES_DIR, filename)


@app.route("/export")
def export_csv():
    selected_date = request.args.get("date", "").strip()
    if selected_date:
        try:
            datetime.strptime(selected_date, "%Y-%m-%d")
            records = _records_for_date(selected_date)
        except ValueError:
            flash("Invalid export date.", "warning")
            return redirect(url_for("index"))
    else:
        records = get_all_attendance()
        today = datetime.now().strftime("%Y-%m-%d")
        if _include_absent_records(today):
            records.extend(get_absent_students(today))
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"attendance_{datetime.now():%Y%m%d_%H%M%S}.csv"
    filepath = REPORTS_DIR / filename
    export_rows = [
        {
            "Name": record["name"],
            "Student Code": record["student_code"] or "",
            "Date": record["date"],
            "Time": record["time"],
            "Status": record["status"],
        }
        for record in records
    ]
    pd.DataFrame(
        export_rows,
        columns=["Name", "Student Code", "Date", "Time", "Status"],
    ).to_csv(filepath, index=False)
    return send_file(filepath, as_attachment=True, download_name=filename, mimetype="text/csv")


@app.route("/health")
def health():
    return {"status": "ok", "database": "connected"}


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
