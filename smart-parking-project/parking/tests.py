from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from .forms import DriverForm
from .models import Driver, Incident, ParkingSession, Vehicle
from .services import ParkingError, check_out_with_face


class DriverEnrollmentFormTests(TestCase):
    def test_driver_enrollment_requires_consent(self):
        form = DriverForm(data={"name": "Test Driver"})

        self.assertFalse(form.is_valid())
        self.assertIn("face_consent", form.errors)


class FaceCameraPageTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="operator", password="test-password")
        self.client.force_login(user)

    def test_exit_page_renders_camera_capture_control(self):
        response = self.client.get("/exit/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="face_capture"')
        self.assertContains(response, "Enable camera")

    def test_driver_registration_page_renders_consent_and_camera(self):
        response = self.client.get("/register/driver/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The driver has consented to local face verification")
        self.assertContains(response, 'name="face_capture"')

    def test_vehicle_registration_page_renders(self):
        response = self.client.get("/register/vehicle/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Vehicle details")
        self.assertContains(response, 'name="plate_number"')

    def test_vehicle_entry_page_renders(self):
        response = self.client.get("/entry/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Start a parking session")
        self.assertContains(response, 'name="plate"')


class OperatorLoginPageTests(TestCase):
    def test_operator_login_page_is_branded(self):
        response = self.client.get("/accounts/login/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome back")
        self.assertContains(response, 'name="username"')

    def test_operator_pages_redirect_to_operator_login(self):
        response = self.client.get("/")

        self.assertRedirects(response, "/accounts/login/?next=/")


class AdminFrontendTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_superuser(username="admin-operator", password="test-password")
        self.client.force_login(user)

    def test_admin_console_uses_parkwise_dashboard(self):
        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Operations console")
        self.assertContains(response, "Parking sessions")
        self.assertContains(response, "/static/admin.css?v=2")

    def test_parking_and_incident_admin_pages_are_styled(self):
        for path in ("/admin/parking/parkingsession/", "/admin/parking/incident/"):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "OPERATIONS CONSOLE")
                self.assertContains(response, "/static/admin.css?v=2")


class DashboardIncidentTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="operator", password="test-password")
        self.client.force_login(user)

    def test_dashboard_handles_unlinked_incidents(self):
        Incident.objects.create(
            incident_type=Incident.Type.FACE_MISMATCH,
            description="Verification failed",
        )
        Incident.objects.create(incident_type=Incident.Type.UNKNOWN_VEHICLE)

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Verification failed")
        self.assertContains(response, "No vehicle linked")


class FaceVerifiedExitTests(TestCase):
    def setUp(self):
        self.driver = Driver.objects.create(name="Test Driver", face_embedding=[0.1, 0.2])
        self.vehicle = Vehicle.objects.create(plate_number="MP07AB1234", driver=self.driver)
        self.session = ParkingSession.objects.create(vehicle=self.vehicle)

    @patch("parking.services.face_matches", return_value=(True, 0.9))
    @patch("parking.services.extract_face_embedding", return_value=[0.1, 0.2])
    def test_matching_face_completes_exit(self, _extract_embedding, _face_matches):
        session = check_out_with_face("MP07AB1234", "camera-capture")

        self.assertEqual(session.status, ParkingSession.Status.OUT)
        self.assertIsNotNone(session.exit_time)
        self.assertFalse(Incident.objects.exists())

    @patch("parking.services.face_matches", return_value=(False, 0.2))
    @patch("parking.services.extract_face_embedding", return_value=[0.9, 0.8])
    def test_nonmatching_face_does_not_complete_exit(self, _extract_embedding, _face_matches):
        with self.assertRaisesMessage(ParkingError, "did not match"):
            check_out_with_face("MP07AB1234", "camera-capture")

        self.session.refresh_from_db()
        self.assertEqual(self.session.status, ParkingSession.Status.IN)
        self.assertEqual(Incident.objects.get().incident_type, Incident.Type.FACE_MISMATCH)

    @patch("parking.services.extract_face_embedding")
    def test_driver_without_enrollment_cannot_exit(self, extract_embedding):
        self.driver.face_embedding = None
        self.driver.save(update_fields=["face_embedding"])

        with self.assertRaisesMessage(ParkingError, "no enrolled face"):
            check_out_with_face("MP07AB1234", "camera-capture")

        extract_embedding.assert_not_called()
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, ParkingSession.Status.IN)
