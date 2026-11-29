# AI-Based Smart Parking

A Django local-operations app for driver and vehicle registry, dashboard, searchable parking sessions, incident records, Excel export, and prototype face verification at vehicle exit. Plate capture/OCR and gate/RFID integration are not implemented.

## Start locally

1. Install Python 3.11 or newer. Face camera support also needs a Python version with compatible NumPy/OpenCV/ONNX Runtime wheels.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`.
4. Install face-camera dependencies: `pip install -r requirements-ai.txt`.
5. Create the database: `python manage.py migrate`.
6. Create an operator account: `python manage.py createsuperuser`.
7. Calibrate a face-match threshold using consented local samples, then set `FACE_MATCH_THRESHOLD` in the server terminal to that numeric value from 0 to 1. Do not use an uncalibrated threshold.
8. Start the server: `python manage.py runserver`.
9. Sign in at `http://127.0.0.1:8000/accounts/login/`. The Django admin remains available at `/admin/`.

The dashboard and operator actions require authentication. `/admin/` provides Django's built-in record management. Entry can be recorded by plate. To enroll a driver, open **Add driver**, record consent, enable the webcam, and capture one face. At exit, enter the plate and capture the driver again. The face embedding is compared locally; the camera frame is not saved. Camera access works on `localhost` or HTTPS. The `buffalo_l` model is downloaded by InsightFace on first use and cached on the machine. The face dependencies could not be installed in the current Python 3.15 environment because no compatible NumPy package is available there; install the AI requirements in a Python environment with compatible wheels.

Exit currently completes automatically on a face match. This prototype does not implement liveness or presentation-attack detection, so a displayed photo or video may fool it. Do not use face matching as the sole control for a physical gate. Calibrate the threshold for the chosen camera/model and review the model's license and local biometric-data requirements before real deployment. Driver embeddings are stored in the local database and are not encrypted by this prototype. If `requirements-ai.txt` cannot install NumPy, use a Python version with compatible wheels (Python 3.15 in the current workspace does not have one available).

## Project map

- `parking/models.py`: drivers, vehicles, sessions and incidents.
- `parking/services.py`: plate normalization and guarded entry/exit rules.
- `parking/views.py`: authenticated dashboard, registry, session actions and Excel export.
- `smart_parking/settings.py`: local SQLite and Django setup.

## AI integration limitations

Plate detection/OCR and gate/RFID integration are not implemented. Face verification is a local prototype; it requires a calibrated `FACE_MATCH_THRESHOLD` and does not provide a production liveness guarantee.
