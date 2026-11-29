from django import forms

from .models import Driver, Vehicle


class DriverForm(forms.ModelForm):
    face_consent = forms.BooleanField(
        required=True,
        label="The driver has consented to local face verification",
    )

    class Meta:
        model = Driver
        fields = ["name", "phone", "email", "photo"]


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = ["plate_number", "make_model", "color", "driver"]
