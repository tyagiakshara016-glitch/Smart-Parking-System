"""Business operations for starting and completing parking sessions."""
import re

from django.db import IntegrityError, transaction
from django.utils import timezone

from .face_verification import (
    FaceCaptureError,
    FaceVerificationUnavailable,
    extract_face_embedding,
    face_matches,
)
from .models import Incident, ParkingSession, Vehicle

PLATE_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{1,4}$")


class ParkingError(Exception):
    """A safe, expected parking workflow error suitable for display to an operator."""


def normalize_plate(raw_text):
    return re.sub(r"[^A-Z0-9]", "", (raw_text or "").upper())


def is_supported_plate(plate):
    return bool(PLATE_PATTERN.fullmatch(normalize_plate(plate)))


def check_in(raw_plate):
    plate = normalize_plate(raw_plate)
    if not is_supported_plate(plate):
        raise ParkingError("The plate text is not a supported registration format.")
    vehicle = Vehicle.objects.filter(plate_number__iexact=plate).first()
    if vehicle is None:
        Incident.objects.create(incident_type=Incident.Type.UNKNOWN_VEHICLE, description=f"Unregistered plate: {plate}")
        raise ParkingError("No registered vehicle matches that plate. An incident was recorded.")
    try:
        with transaction.atomic():
            vehicle = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
            if ParkingSession.objects.filter(vehicle=vehicle, status=ParkingSession.Status.IN).exists():
                raise ParkingError("This vehicle already has an active parking session.")
            return ParkingSession.objects.create(vehicle=vehicle)
    except IntegrityError as exc:
        raise ParkingError("An active session already exists for this vehicle.") from exc


def check_out(raw_plate, face_verified=False):
    plate = normalize_plate(raw_plate)
    if not is_supported_plate(plate):
        raise ParkingError("The plate text is not a supported registration format.")
    vehicle = Vehicle.objects.filter(plate_number__iexact=plate).first()
    if vehicle is None:
        Incident.objects.create(incident_type=Incident.Type.UNKNOWN_VEHICLE, description=f"Exit attempt for unregistered plate: {plate}")
        raise ParkingError("No registered vehicle matches that plate. An incident was recorded.")
    session = ParkingSession.objects.filter(vehicle=vehicle, status=ParkingSession.Status.IN).first()
    if session is None:
        raise ParkingError("There is no active parking session for this vehicle.")
    if not face_verified:
        Incident.objects.create(vehicle=vehicle, incident_type=Incident.Type.FACE_MISMATCH,
                                description="Exit was not completed because driver verification was not confirmed.")
        raise ParkingError("Driver verification is required before exit can be completed.")
    with transaction.atomic():
        session = ParkingSession.objects.select_for_update().get(pk=session.pk, status=ParkingSession.Status.IN)
        session.status = ParkingSession.Status.OUT
        session.exit_time = timezone.now()
        session.save(update_fields=["status", "exit_time"])
        return session


def check_out_with_face(raw_plate, face_capture):
    plate = normalize_plate(raw_plate)
    if not is_supported_plate(plate):
        raise ParkingError("The plate text is not a supported registration format.")
    vehicle = Vehicle.objects.select_related("driver").filter(plate_number__iexact=plate).first()
    if vehicle is None:
        Incident.objects.create(incident_type=Incident.Type.UNKNOWN_VEHICLE,
                                description=f"Exit attempt for unregistered plate: {plate}")
        raise ParkingError("No registered vehicle matches that plate. An incident was recorded.")
    session = ParkingSession.objects.filter(vehicle=vehicle, status=ParkingSession.Status.IN).first()
    if session is None:
        raise ParkingError("There is no active parking session for this vehicle.")
    if not vehicle.driver.face_embedding:
        raise ParkingError("This driver has no enrolled face. Re-register the driver with their consent.")
    if not face_capture:
        raise ParkingError("Capture a face with the camera before verifying exit.")

    try:
        candidate = extract_face_embedding(face_capture)
        matched, _similarity = face_matches(vehicle.driver.face_embedding, candidate)
    except FaceCaptureError as exc:
        Incident.objects.create(vehicle=vehicle, incident_type=Incident.Type.FACE_MISMATCH,
                                description=f"Exit verification failed: {exc}")
        raise ParkingError(str(exc)) from exc
    except FaceVerificationUnavailable as exc:
        raise ParkingError(str(exc)) from exc

    if not matched:
        Incident.objects.create(vehicle=vehicle, incident_type=Incident.Type.FACE_MISMATCH,
                                description="Exit was not completed because the face did not match the enrolled driver.")
        raise ParkingError("The camera face did not match the enrolled driver. An incident was recorded.")
    return check_out(plate, face_verified=True)
