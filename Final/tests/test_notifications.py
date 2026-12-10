import unittest
from datetime import date, datetime, time
from unittest.mock import patch

from models import notificacion


class NotificationCursor:
    def __init__(self):
        self.query = ""
        self.params = ()

    def execute(self, query, *params):
        self.query = query
        self.params = params
        return self

    def fetchall(self):
        return [
            (
                1,
                "Recordatorio",
                "Sistema",
                datetime(2026, 11, 22, 10, 0),
                "Enviada",
                "Recordatorio: tu cita es mañana.",
                17,
                date(2026, 11, 23),
                time(9, 0),
                "Medicina general",
            ),
            (
                2,
                "Confirmación",
                "Sistema",
                datetime(2026, 11, 22, 11, 0),
                "Registrada",
                "Tu asistencia quedó registrada.",
                None,
                None,
                None,
                None,
            ),
        ]


class NotificationConnection:
    def __init__(self):
        self._cursor = NotificationCursor()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def cursor(self):
        return self._cursor


class PatientNotificationTests(unittest.TestCase):
    def test_unbounded_history_includes_related_appointment_and_cleans_message(self):
        connection = NotificationConnection()
        with patch(
            "models.notificacion.get_connection",
            return_value=connection,
        ):
            notifications = notificacion.list_for_patient(7, limit=None)

        self.assertNotIn("TOP (?)", connection._cursor.query)
        self.assertEqual(connection._cursor.params, (7,))
        self.assertEqual(notifications[0]["Tipo"], "Recordatorio")
        self.assertEqual(notifications[0]["Mensaje"], "tu cita es mañana.")
        self.assertEqual(notifications[0]["Especialidad"], "Medicina general")
        self.assertEqual(notifications[0]["FechaCita"], date(2026, 11, 23))
        self.assertEqual(
            notifications[1]["Mensaje"],
            "Tu asistencia quedó registrada.",
        )


if __name__ == "__main__":
    unittest.main()
