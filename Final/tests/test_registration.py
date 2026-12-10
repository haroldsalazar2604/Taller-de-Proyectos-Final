import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import app as application
from models import paciente, usuario
from werkzeug.security import check_password_hash


class PatientCreateCursor:
    def __init__(self, is_identity, next_id=1):
        self.is_identity = is_identity
        self.next_id = next_id
        self.queries = []
        self.params = []

    def execute(self, query, *params):
        self.queries.append(query)
        self.params.append(params)
        return self

    def fetchone(self):
        if "COLUMNPROPERTY" in self.queries[-1]:
            return (self.is_identity,)
        if "MAX(IdPaciente)" in self.queries[-1]:
            return (self.next_id,)
        return (42,)


class RegistrationCursor:
    def __init__(self, fail_on_user_insert=False):
        self.fail_on_user_insert = fail_on_user_insert
        self.row = None
        self.user_insert = None

    def execute(self, query, *params):
        if "SELECT 1 FROM Pacientes" in query:
            self.row = None
        elif "INSERT INTO Usuarios" in query:
            if self.fail_on_user_insert:
                raise RuntimeError("Falló la creación del usuario.")
            self.user_insert = (query, params)
        return self

    def fetchone(self):
        return self.row


class RegistrationConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


class PatientRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.fields = {
            "dni": "70000001",
            "nombres": "Juan",
            "apellidos": "Pérez",
            "telefono": "900000000",
            "correo": "juan@example.com",
        }

    def test_patient_create_handles_schema_without_identity_column(self):
        cursor = PatientCreateCursor(is_identity=0, next_id=43)

        patient_id = paciente.create(cursor, self.fields)

        self.assertEqual(patient_id, 42)
        insert_query = cursor.queries[-1]
        insert_params = cursor.params[-1]
        self.assertIn("IdPaciente", insert_query)
        self.assertEqual(insert_params[0], 43)
        self.assertEqual(insert_params[1], self.fields["dni"])

    def test_registration_creates_linked_account_with_dni_password_hash(self):
        cursor = RegistrationCursor()
        connection = RegistrationConnection(cursor)

        with (
            patch("models.usuario.get_connection", return_value=connection),
            patch("models.usuario.paciente.create", return_value=42) as create_patient,
        ):
            usuario.register_patient(self.fields)

        create_patient.assert_called_once_with(cursor, self.fields)
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        query, params = cursor.user_insert
        self.assertIn("IdPaciente", query)
        self.assertEqual(params[0], self.fields["dni"])
        self.assertTrue(check_password_hash(params[1], self.fields["dni"]))
        self.assertEqual(params[2], 42)

    def test_registration_rolls_back_if_user_insert_fails(self):
        cursor = RegistrationCursor(fail_on_user_insert=True)
        connection = RegistrationConnection(cursor)

        with (
            patch("models.usuario.get_connection", return_value=connection),
            patch("models.usuario.paciente.create", return_value=42),
            self.assertRaises(RuntimeError),
        ):
            usuario.register_patient(self.fields)

        self.assertFalse(connection.committed)
        self.assertTrue(connection.rolled_back)

    def test_registration_form_does_not_require_a_separate_password(self):
        client = application.app.test_client()
        page = client.get("/registro")
        csrf_token = re.search(
            r'name="_csrf_token" value="([^"]+)"',
            page.get_data(as_text=True),
        ).group(1)

        with patch("app.usuario.register_patient") as register_patient:
            response = client.post(
                "/registro",
                data={"_csrf_token": csrf_token, **self.fields},
            )

        self.assertEqual(response.status_code, 302)
        register_patient.assert_called_once_with(self.fields)


class PatientAccountMigrationTests(unittest.TestCase):
    def test_migration_creates_account_with_hashed_dni_and_patient_link(self):
        missing_patient = SimpleNamespace(IdPaciente=42, DNI="70000001")
        cursor = MigrationCursor(missing_patients=[missing_patient])
        connection = RegistrationConnection(cursor)

        with patch("models.usuario.get_connection", return_value=connection):
            result = usuario.migrate_existing_patients()

        self.assertEqual(result, {"created": 1, "linked": 1})
        self.assertTrue(connection.committed)
        query, params = cursor.user_insert
        self.assertIn("IdPaciente", query)
        self.assertEqual(params[0], missing_patient.DNI)
        self.assertTrue(check_password_hash(params[1], missing_patient.DNI))
        self.assertEqual(params[2], missing_patient.IdPaciente)


class MigrationCursor:
    def __init__(self, missing_patients):
        self.missing_patients = missing_patients
        self.row = None
        self.rowcount = 1
        self.user_insert = None

    def execute(self, query, *params):
        if "SELECT COUNT(*)" in query:
            self.row = (0,)
        elif "UPDATE u" in query:
            self.rowcount = 1
        elif "SELECT p.IdPaciente, p.DNI" in query:
            self.row = None
        elif "INSERT INTO Usuarios" in query:
            self.user_insert = (query, params)
        return self

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.missing_patients


if __name__ == "__main__":
    unittest.main()
