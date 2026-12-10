from werkzeug.security import check_password_hash, generate_password_hash

from database.conexion import get_connection
from models import paciente


def authenticate(username, password):
    with get_connection() as connection:
        row = connection.cursor().execute(
            """
            SELECT u.IdUsuario, u.Usuario, u.Clave, u.Rol, p.IdPaciente
            FROM Usuarios u
            LEFT JOIN Pacientes p ON p.IdPaciente = u.IdPaciente
            WHERE u.Usuario = ? AND u.Estado = 1
            """,
            username,
        ).fetchone()
    if row and check_password_hash(row.Clave, password):
        return {
            "IdUsuario": row.IdUsuario,
            "Usuario": row.Usuario,
            "Rol": row.Rol,
            "IdPaciente": row.IdPaciente,
        }
    return None


def get_access_state(user_id):
    with get_connection() as connection:
        row = connection.cursor().execute(
            """
            SELECT u.IdUsuario, u.Usuario, u.Rol, u.Estado, p.IdPaciente
            FROM Usuarios u
            LEFT JOIN Pacientes p ON p.IdPaciente = u.IdPaciente
            WHERE u.IdUsuario = ?
            """,
            user_id,
        ).fetchone()
    if not row:
        return None
    return {
        "IdUsuario": row.IdUsuario,
        "Usuario": row.Usuario,
        "Rol": row.Rol,
        "Estado": bool(row.Estado),
        "IdPaciente": row.IdPaciente,
    }


def register_patient(fields):
    with get_connection() as connection:
        try:
            cursor = connection.cursor()
            exists = cursor.execute(
                "SELECT 1 FROM Pacientes WHERE DNI = ? UNION SELECT 1 FROM Usuarios WHERE Usuario = ?",
                fields["dni"],
                fields["dni"],
            ).fetchone()
            if exists:
                raise ValueError("Ya existe una cuenta registrada con ese DNI.")

            patient_id = paciente.create(cursor, fields)
            cursor.execute(
                """
                INSERT INTO Usuarios (Usuario, Clave, Rol, Estado, IdPaciente)
                VALUES (?, ?, 'Paciente', 1, ?)
                """,
                fields["dni"],
                generate_password_hash(fields["dni"]),
                patient_id,
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def migrate_existing_patients():
    with get_connection() as connection:
        try:
            cursor = connection.cursor()
            conflicts = cursor.execute(
                """
                SELECT COUNT(*)
                FROM Pacientes p
                WHERE EXISTS (
                    SELECT 1
                    FROM Usuarios u
                    WHERE u.Usuario = p.DNI
                      AND (
                          u.Rol <> 'Paciente'
                          OR (u.IdPaciente IS NOT NULL AND u.IdPaciente <> p.IdPaciente)
                      )
                )
                OR EXISTS (
                    SELECT 1
                    FROM Usuarios u
                    WHERE u.IdPaciente = p.IdPaciente
                      AND (u.Usuario <> p.DNI OR u.Rol <> 'Paciente')
                )
                """
            ).fetchone()[0]
            if conflicts:
                raise ValueError(
                    "Hay cuentas que entran en conflicto con el DNI o el vínculo del paciente. "
                    "No se modificaron datos."
                )

            linked = cursor.execute(
                """
                UPDATE u
                SET IdPaciente = p.IdPaciente
                FROM Usuarios u
                JOIN Pacientes p ON p.DNI = u.Usuario
                WHERE u.Rol = 'Paciente' AND u.IdPaciente IS NULL
                """
            ).rowcount
            missing_patients = cursor.execute(
                """
                SELECT p.IdPaciente, p.DNI
                FROM Pacientes p
                WHERE NOT EXISTS (
                    SELECT 1 FROM Usuarios u WHERE u.IdPaciente = p.IdPaciente
                )
                  AND NOT EXISTS (
                    SELECT 1 FROM Usuarios u WHERE u.Usuario = p.DNI
                )
                ORDER BY p.IdPaciente
                """
            ).fetchall()
            for patient_row in missing_patients:
                cursor.execute(
                    """
                    INSERT INTO Usuarios (Usuario, Clave, Rol, Estado, IdPaciente)
                    VALUES (?, ?, 'Paciente', 1, ?)
                    """,
                    patient_row.DNI,
                    generate_password_hash(patient_row.DNI),
                    patient_row.IdPaciente,
                )

            connection.commit()
            return {"created": len(missing_patients), "linked": max(linked, 0)}
        except Exception:
            connection.rollback()
            raise


def create_admin(username, password_hash):
    with get_connection() as connection:
        cursor = connection.cursor()
        if cursor.execute("SELECT 1 FROM Usuarios WHERE Usuario = ?", username).fetchone():
            raise ValueError("Ese nombre de usuario ya está registrado.")
        cursor.execute(
            "INSERT INTO Usuarios (Usuario, Clave, Rol, Estado) VALUES (?, ?, 'Administrador', 1)",
            username,
            password_hash,
        )
        connection.commit()


def toggle_status(user_id):
    with get_connection() as connection:
        cursor = connection.cursor()
        updated = cursor.execute(
            "UPDATE Usuarios SET Estado = CASE WHEN Estado = 1 THEN 0 ELSE 1 END WHERE IdUsuario = ? AND Rol <> 'Administrador'",
            user_id,
        ).rowcount
        if not updated:
            raise ValueError("No se encontró el usuario o no se puede bloquear una cuenta administradora.")
        connection.commit()


def list_users():
    with get_connection() as connection:
        rows = connection.cursor().execute(
            """
            SELECT u.IdUsuario, u.Usuario, u.Rol, u.Estado, p.Nombres, p.Apellidos
            FROM Usuarios u
            LEFT JOIN Pacientes p ON p.IdPaciente = u.IdPaciente
            ORDER BY u.Rol, u.Usuario
            """
        ).fetchall()
    names = ("IdUsuario", "Usuario", "Rol", "Estado", "Nombres", "Apellidos")
    return [dict(zip(names, row)) for row in rows]


def update_role(user_id, role):
    if role not in ("Paciente", "Administrador"):
        raise ValueError("El rol indicado no es válido.")
    with get_connection() as connection:
        cursor = connection.cursor()
        current = cursor.execute(
            "SELECT Rol FROM Usuarios WHERE IdUsuario = ?",
            user_id,
        ).fetchone()
        if not current:
            raise ValueError("No se encontró el usuario.")
        if role == "Paciente" and not cursor.execute(
            """
            SELECT 1 FROM Pacientes p
            JOIN Usuarios u ON u.IdPaciente = p.IdPaciente
            WHERE u.IdUsuario = ?
            """,
            user_id,
        ).fetchone():
            raise ValueError("No se puede asignar el rol Paciente sin un perfil de paciente asociado.")
        if current.Rol == "Administrador" and role == "Paciente":
            admin_count = cursor.execute(
                "SELECT COUNT(*) FROM Usuarios WHERE Rol = 'Administrador' AND Estado = 1"
            ).fetchone()[0]
            if admin_count <= 1:
                raise ValueError("No se puede retirar el único acceso administrador activo.")
        updated = cursor.execute(
            "UPDATE Usuarios SET Rol = ? WHERE IdUsuario = ?",
            role,
            user_id,
        ).rowcount
        if not updated:
            raise ValueError("No se encontró el usuario.")
        connection.commit()
