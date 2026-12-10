import re
import unittest
from datetime import datetime
from unittest.mock import patch

import app as application
from models import paciente


class ContactUpdateCursor:
    def __init__(self, rowcount=1):
        self.rowcount = rowcount
        self.query = ""
        self.params = ()

    def execute(self, query, *params):
        self.query = query
        self.params = params
        return self


class ContactUpdateConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        return False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True


class PatientViewTests(unittest.TestCase):
    def setUp(self):
        self.client = application.app.test_client()
        self.account = {
            "IdUsuario": 12,
            "Usuario": "70000001",
            "Rol": "Paciente",
            "Estado": True,
            "IdPaciente": 7,
        }
        self.profile = {
            "IdPaciente": 7,
            "DNI": "70000001",
            "Nombres": "Ana",
            "Apellidos": "Pérez",
            "Telefono": "900000000",
            "Correo": "ana@example.com",
        }
        with self.client.session_transaction() as browser_session:
            browser_session["user_id"] = self.account["IdUsuario"]
            browser_session["username"] = self.account["Usuario"]
            browser_session["role"] = self.account["Rol"]
            browser_session["patient_id"] = self.account["IdPaciente"]

    def get_csrf_token(self, path):
        with (
            patch("app.usuario.get_access_state", return_value=self.account),
            patch("app.paciente.get_by_id", return_value=self.profile),
        ):
            response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return re.search(
            r'name="_csrf_token" value="([^"]+)"',
            response.get_data(as_text=True),
        ).group(1)

    def test_profile_update_accepts_valid_contact_data(self):
        csrf_token = self.get_csrf_token("/perfil")
        updated_contact = {
            "_csrf_token": csrf_token,
            "telefono": "911222333",
            "correo": "ana.nueva@example.com",
        }
        with (
            patch("app.usuario.get_access_state", return_value=self.account),
            patch("app.paciente.get_by_id", return_value=self.profile),
            patch("app.paciente.update_contact") as update_contact,
        ):
            response = self.client.post("/perfil", data=updated_contact)

        self.assertEqual(response.status_code, 302)
        update_contact.assert_called_once_with(
            self.account["IdPaciente"],
            {"telefono": "911222333", "correo": "ana.nueva@example.com"},
        )

    def test_profile_rejects_invalid_email_without_writing(self):
        csrf_token = self.get_csrf_token("/perfil")
        with (
            patch("app.usuario.get_access_state", return_value=self.account),
            patch("app.paciente.get_by_id", return_value=self.profile),
            patch("app.paciente.update_contact") as update_contact,
        ):
            response = self.client.post(
                "/perfil",
                data={
                    "_csrf_token": csrf_token,
                    "telefono": "911222333",
                    "correo": "correo-invalido",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Ingresa un correo electrónico válido.", response.get_data(as_text=True))
        update_contact.assert_not_called()

    def test_contact_update_persists_only_contact_fields(self):
        cursor = ContactUpdateCursor()
        connection = ContactUpdateConnection(cursor)
        with patch("models.paciente.get_connection", return_value=connection):
            paciente.update_contact(
                7,
                {"telefono": "911222333", "correo": "ana.nueva@example.com"},
            )

        self.assertIn("UPDATE Pacientes SET Telefono = ?, Correo = ?", cursor.query)
        self.assertEqual(cursor.params, ("911222333", "ana.nueva@example.com", 7))
        self.assertTrue(connection.committed)

    def test_contact_update_reports_missing_patient(self):
        cursor = ContactUpdateCursor(rowcount=0)
        connection = ContactUpdateConnection(cursor)
        with (
            patch("models.paciente.get_connection", return_value=connection),
            self.assertRaisesRegex(ValueError, "No se encontró el perfil de paciente"),
        ):
            paciente.update_contact(
                404,
                {"telefono": "911222333", "correo": "ana.nueva@example.com"},
            )

        self.assertFalse(connection.committed)

    def test_notifications_page_requests_full_patient_history(self):
        with (
            patch("app.usuario.get_access_state", return_value=self.account),
            patch("app.notificacion.list_for_patient", return_value=[
                {
                    "Tipo": "Recordatorio",
                    "Mensaje": "Tu cita es mañana.",
                    "FechaEnvio": datetime(2026, 11, 22, 10, 0),
                    "Canal": "Sistema",
                    "Estado": "Registrada",
                    "IdCita": 18,
                    "Especialidad": "Medicina general",
                    "FechaCita": datetime(2026, 11, 23).date(),
                    "HoraCita": datetime.strptime("09:00", "%H:%M").time(),
                }
            ]) as list_notifications,
        ):
            response = self.client.get("/notificaciones")

        self.assertEqual(response.status_code, 200)
        list_notifications.assert_called_once_with(7, limit=None)
        page = response.get_data(as_text=True)
        self.assertIn("Historial completo de notificaciones", page)
        self.assertIn("Medicina general", page)
        self.assertIn("Registrada", page)

    def test_administrator_cannot_open_patient_profile(self):
        admin = {**self.account, "Rol": "Administrador", "IdPaciente": None}
        with (
            patch("app.usuario.get_access_state", return_value=admin),
            patch("app.paciente.get_by_id") as get_profile,
        ):
            response = self.client.get("/perfil")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin", response.headers["Location"])
        get_profile.assert_not_called()


if __name__ == "__main__":
    unittest.main()
