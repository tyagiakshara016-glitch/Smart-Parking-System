from django.core.validators import RegexValidator
from django.db import models


plate_validator = RegexValidator(
    regex=r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{1,4}$",
    message="Enter a supported Indian registration number, for example MP07AB1234.",
)


class Driver(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    photo = models.ImageField(upload_to="drivers/", blank=True)
    # Prototype storage only. Keep private and replace with encrypted storage for deployment.
    face_embedding = models.JSONField(blank=True, null=True, editable=False)
    face_consent_at = models.DateTimeField(blank=True, null=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Vehicle(models.Model):
    plate_number = models.CharField(max_length=15, unique=True, validators=[plate_validator])
    make_model = models.CharField(max_length=100, blank=True)
    color = models.CharField(max_length=40, blank=True)
    driver = models.ForeignKey(Driver, on_delete=models.PROTECT, related_name="vehicles")
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.plate_number = self.plate_number.upper().replace(" ", "").replace("-", "")
        super().save(*args, **kwargs)

    def __str__(self):
        return self.plate_number


class ParkingSession(models.Model):
    class Status(models.TextChoices):
        IN = "IN", "Inside"
        OUT = "OUT", "Exited"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="sessions")
    entry_time = models.DateTimeField(auto_now_add=True)
    exit_time = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=3, choices=Status.choices, default=Status.IN)

    class Meta:
        ordering = ["-entry_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle"], condition=models.Q(status="IN"), name="one_active_session_per_vehicle"
            )
        ]

    def __str__(self):
        return f"{self.vehicle.plate_number} - {self.status}"


class Incident(models.Model):
    class Type(models.TextChoices):
        UNKNOWN_VEHICLE = "UNKNOWN_VEHICLE", "Unknown vehicle"
        FACE_MISMATCH = "FACE_MISMATCH", "Face verification failed"
        PLATE_UNREADABLE = "PLATE_UNREADABLE", "Plate could not be read"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, blank=True, null=True, related_name="incidents")
    incident_type = models.CharField(max_length=32, choices=Type.choices)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_incident_type_display()} at {self.created_at:%Y-%m-%d %H:%M}"
