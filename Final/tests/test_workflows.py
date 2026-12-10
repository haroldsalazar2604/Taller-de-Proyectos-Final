import unittest
from datetime import date, time, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from flask import session

import app as application
from models import cita, lista_espera


class FakeCursor:
    def __init__(self, appointment=None, waiter=None):
        self.appointment = appointment
        self.waiter = waiter
        self.last_row = None
        self.queries = []
        self.rowcount = 1

    def execute(self, query, *params):
        self.queries.append((query, params))
        if "SELECT IdEspecialidad, Fecha, Hora FROM Citas WITH" in query:
            self.last_row = self.appointment
        elif "SELECT 1 FROM Citas WITH" in query:
            self.last_row = None
        elif "SELECT TOP 1 l.IdLista" in query:
            self.last_row = self.waiter
        elif "OUTPUT INSERTED.IdCita" in query:
            self.last_row = (82,)
        else:
            self.last_row = None
        return self

    def fetchone(self):
        return self.last_row


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True


class AppointmentFlowTests(unittest.TestCase):
    def test_rescheduling_reassigns_released_slot(self):
        old_date = date.today() + timedelta(days=1)
        new_date = date.today() + timedelta(days=2)
        appointment = SimpleNamespace(
            IdEspecialidad=4,
            Fecha=old_date,
            Hora=time(9, 0),
        )
        waiter = SimpleNamespace(IdLista=12, IdPaciente=36)
        cursor = FakeCursor(appointment=appointment, waiter=waiter)
        connection = FakeConnection(cursor)

        with patch("models.cita.get_connection", return_value=connection):
            cita.reschedule_appointment(82, 9, new_date.isoformat(), "10:00")

        self.assertTrue(connection.committed)
        self.assertTrue(any("INSERT INTO Citas" in query for query, _ in cursor.queries))
        self.assertTrue(any("INSERT INTO Notificaciones" in query for query, _ in cursor.queries))
        self.assertTrue(any("DELETE FROM ListaEspera" in query for query, _ in cursor.queries))

    def test_waitlist_priority_must_be_in_defined_levels(self):
        with patch("models.lista_espera.get_connection") as get_connection:
            for priority in (0, 4):
                with self.subTest(priority=priority), self.assertRaises(ValueError):
                    lista_espera.update_priority(1, priority)
        get_connection.assert_not_called()

    def test_cancellation_rejects_an_expired_appointment(self):
        cursor = FakeCursor()
        connection = FakeConnection(cursor)
        with patch("models.cita.get_connection", return_value=connection):
            with self.assertRaises(ValueError):
                cita.cancel_appointment(82, 9)

        self.assertIn("GETDATE()", cursor.queries[0][0])
        self.assertEqual(len(cursor.queries), 1)
        self.assertFalse(connection.committed)

    def test_blocked_session_is_cleared_on_next_protected_request(self):
        client = application.app.test_client()
        with client.session_transaction() as browser_session:
            browser_session["user_id"] = 17
            browser_session["username"] = "blocked-user"
            browser_session["role"] = "Paciente"
            browser_session["patient_id"] = 23

        with patch("app.usuario.get_access_state", return_value=None):
            response = client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        with client.session_transaction() as browser_session:
            self.assertNotIn("user_id", browser_session)

    def test_changed_role_is_refreshed_before_route_authorization(self):
        client = application.app.test_client()
        with client.session_transaction() as browser_session:
            browser_session["user_id"] = 17
            browser_session["username"] = "changed-user"
            browser_session["role"] = "Paciente"
            browser_session["patient_id"] = 23

        account = {
            "IdUsuario": 17,
            "Usuario": "changed-user",
            "Rol": "Administrador",
            "Estado": True,
            "IdPaciente": None,
        }
        with patch("app.usuario.get_access_state", return_value=account):
            response = client.get("/api/horarios")

        self.assertEqual(response.status_code, 403)
        with client.session_transaction() as browser_session:
            self.assertEqual(browser_session["role"], "Administrador")
            self.assertIsNone(browser_session["patient_id"])


if __name__ == "__main__":
    unittest.main()
