from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("register/driver/", views.register_driver, name="register_driver"),
    path("register/vehicle/", views.register_vehicle, name="register_vehicle"),
    path("entry/", views.entry, name="entry"),
    path("exit/", views.exit, name="exit"),
    path("export/sessions.xlsx", views.export_sessions, name="export_sessions"),
]
