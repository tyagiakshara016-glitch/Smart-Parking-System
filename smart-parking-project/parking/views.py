from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from openpyxl import Workbook

from .forms import DriverForm, VehicleForm
from .models import Driver, Incident, ParkingSession, Vehicle
from .services import ParkingError, check_in, check_out_with_face
from .face_verification import FaceCaptureError, FaceVerificationUnavailable, extract_face_embedding


@login_required
def dashboard(request):
    query = request.GET.get("plate", "").strip()
    sessions = ParkingSession.objects.select_related("vehicle", "vehicle__driver")
    if query:
        sessions = sessions.filter(vehicle__plate_number__icontains=query.upper())
    context = {
        "vehicle_count": Vehicle.objects.count(),
        "driver_count": Driver.objects.count(),
        "inside_count": ParkingSession.objects.filter(status=ParkingSession.Status.IN).count(),
        "incident_count": Incident.objects.filter(resolved=False).count(),
        "sessions": sessions[:12],
        "incidents": Incident.objects.select_related("vehicle")[:6],
        "query": query,
    }
    return render(request, "parking/dashboard.html", context)


@login_required
def register_driver(request):
    form = DriverForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            embedding = extract_face_embedding(request.POST.get("face_capture", ""))
        except (FaceCaptureError, FaceVerificationUnavailable) as exc:
            messages.error(request, str(exc))
            return render(request, "parking/form.html", {"form": form, "title": "Register driver"})
        driver = form.save(commit=False)
        driver.face_embedding = embedding
        driver.face_consent_at = timezone.now()
        driver.save()
        messages.success(request, f"Driver {driver.name} registered.")
        return redirect("register_vehicle")
    return render(request, "parking/form.html", {"form": form, "title": "Register driver"})


@login_required
def register_vehicle(request):
    form = VehicleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        vehicle = form.save()
        messages.success(request, f"Vehicle {vehicle.plate_number} registered.")
        return redirect("dashboard")
    return render(request, "parking/form.html", {"form": form, "title": "Register vehicle"})


@login_required
def entry(request):
    return _session_action(request, action="entry")


@login_required
def exit(request):
    return _session_action(request, action="exit")


def _session_action(request, action):
    if request.method == "POST":
        try:
            if action == "entry":
                session = check_in(request.POST.get("plate", ""))
            else:
                session = check_out_with_face(
                    request.POST.get("plate", ""),
                    request.POST.get("face_capture", ""),
                )
            messages.success(request, f"{session.vehicle.plate_number} session recorded: {session.get_status_display()}.")
            return redirect("dashboard")
        except ParkingError as exc:
            messages.error(request, str(exc))
    return render(request, "parking/action.html", {"action": action})


@login_required
@require_POST
def export_sessions(request):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Parking sessions"
    sheet.append(["Plate", "Driver", "Entry time", "Exit time", "Status"])
    for session in ParkingSession.objects.select_related("vehicle", "vehicle__driver"):
        sheet.append([session.vehicle.plate_number, session.vehicle.driver.name,
                      session.entry_time.strftime("%Y-%m-%d %H:%M:%S"),
                      session.exit_time.strftime("%Y-%m-%d %H:%M:%S") if session.exit_time else "",
                      session.get_status_display()])
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="parking-sessions.xlsx"'
    workbook.save(response)
    return response
