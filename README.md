# AI-Based Smart Attendance System Using Face Recognition

A local Python application based on the supplied project report. It registers students with a full name, student code, and profile photo; verifies attendance against that saved face using an uploaded or camera photo; records one successful attendance entry per student per day in SQLite; and provides a dashboard with date filtering and CSV export.

## Requirements

- Windows 10/11, macOS, or Linux
- Python **3.10 (64-bit) recommended**
- Webcam
- Internet connection for the first dependency installation and Bootstrap CDN (the recognition and database run locally)

> `face-recognition` depends on `dlib`, which is the most installation-sensitive dependency. Use a fresh virtual environment. Python 3.10 is recommended for the smoothest compatibility; newer Python versions may not have compatible prebuilt wheels on every OS.

## Install (Windows PowerShell)

```powershell
cd smart-attendance-system
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip wheel "setuptools<81"
pip install -r requirements.txt
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.

## Install (macOS / Linux)

```bash
cd smart-attendance-system
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip wheel "setuptools<81"
pip install -r requirements.txt
```

On Linux, if OpenCV or dlib reports missing system libraries/build tools, install your distribution's Python development headers, CMake, and C/C++ build tools before retrying. On Windows, dlib may require CMake and Visual Studio C++ Build Tools if a compatible wheel is unavailable. Do not install random unofficial wheels from untrusted sites.

## Run the project

Open a terminal in the project root and activate the virtual environment for every terminal session.

### 1. Register students and take attendance

Start the dashboard:

```bash
python app.py
```

Open <http://127.0.0.1:5000>, choose **Register student**, and enter the student's full name and code (for example `BWU/BTA/23/357`). Upload a clear JPG/PNG with one face, or allow browser camera access and take a photo. The photo and face encoding are stored locally.

Choose **Take attendance**, enter the registered name, and upload a new photo or take one with the camera. Attendance is marked **Present** only when exactly one face is detected and it matches that student's saved face profile. Each student can be marked present once per day. Failed or mismatched checks do not mark attendance.

Students without a successful match appear as **Absent** after 23:59 local time. Their absent rows are generated for display/export and are not written as attendance events to the database. The registered and present-today dashboard totals update after each successful registration or check.

### Legacy webcam scripts

The original command-line capture and live webcam scripts remain available:

```bash
python src/add_faces.py
python src/encode_faces.py
python src/recognize.py
```

These scripts use the separate `dataset/` and `encodings/` workflow. New dashboard registrations use their own saved profile photo and do not require retraining this legacy model.

Use the dashboard date filter and Export CSV button to review attendance.

## Project structure

```text
smart-attendance-system/
├── app.py
├── requirements.txt
├── README.md
├── src/
│   ├── database.py
│   ├── add_faces.py
│   ├── encode_faces.py
│   └── recognize.py
├── templates/index.html
├── static/style.css
├── static/camera.js
├── student_images/          # local student profile photos (generated)
├── dataset/                 # captured images (created/filled by registration)
├── encodings/               # trained encodings (generated)
├── database/                # SQLite database (generated)
└── attendance_reports/      # CSV exports (generated)
```

## Common errors

- **`No module named face_recognition`**: activate the venv and run `pip install -r requirements.txt`.
- **dlib build / CMake error**: confirm Python 3.10 64-bit, install CMake and C++ build tools, then retry. If your environment cannot build dlib, use a compatible Python 3.10 environment rather than changing random package versions.
- **Cannot open webcam**: close Zoom/Teams/browser camera tabs, allow camera permission, and check that the webcam is connected. The scripts use camera index `0` by default.
- **No trained model found**: run registration, then `python src/encode_faces.py`.
- **No usable faces found**: capture again in bright, even lighting with the face looking toward the camera. Avoid blurry or very small faces.
- **Unknown face / wrong match**: capture more varied, clear images for each registered student. The matching threshold is `0.48` in `src/recognize.py`; lowering it makes matching stricter, while raising it can increase false matches.
- **Dashboard is empty**: make sure the recognized name has been registered and that the recognition script has run. The dashboard reads the same `database/attendance.db` file.
- **Camera access is blocked**: allow camera access for `http://127.0.0.1:5000`, or upload a JPG/PNG instead.
- **Face recognition is unavailable**: install the project requirements. On Windows, `dlib` may need CMake and Visual Studio C++ Build Tools; the dashboard can load, but registration and photo verification require face-recognition dependencies.
- **Legacy student has no saved profile photo**: register that student through the dashboard before using photo-verified attendance.
- **Port 5000 is busy**: change `port=5000` near the bottom of `app.py` to another free port, such as `5001`.

## Notes and limitations

- This is a student/demo project, not a production biometric attendance system. Face recognition can make false matches and can be spoofed by photos/videos; there is no liveness detection in this version.
- Obtain informed consent before collecting face images. Restrict access to the dataset, encoding file, and database; do not publish them. Provide a way to delete a person's data when required.
- Dashboard registration stores profile photos under `student_images/` and face encodings in SQLite. Protect these biometric data as sensitive personal information.
- The database stores a student's name with each attendance row. Attendance is unique per registered student per calendar day.
- The dashboard is intended for local use. Before deploying to a network, add authentication, HTTPS, access controls, secure secret management, audit logging, and a proper biometric-data retention policy.
