from django.contrib import admin

from .models import Driver, Incident, ParkingSession, Vehicle


admin.site.site_header = "Parkwise Operations"
admin.site.site_title = "Parkwise Admin"
admin.site.index_title = "Operations console"


@admin.register(Driver)
class DriverAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email", "face_consent_at", "created_at")
    search_fields = ("name", "phone", "email")


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("plate_number", "make_model", "color", "driver")
    search_fields = ("plate_number", "driver__name")


@admin.register(ParkingSession)
class ParkingSessionAdmin(admin.ModelAdmin):
    list_display = ("vehicle", "entry_time", "exit_time", "status")
    list_filter = ("status",)
    search_fields = ("vehicle__plate_number", "vehicle__driver__name")


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("incident_type", "vehicle", "created_at", "resolved")
    list_filter = ("incident_type", "resolved")
    search_fields = ("description", "vehicle__plate_number")
