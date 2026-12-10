from database.conexion import get_connection


def join(patient_id, specialty_id):
    if not patient_id or not specialty_id:
        raise ValueError("Selecciona una especialidad.")
    with get_connection() as connection:
        cursor = connection.cursor()
        if not cursor.execute("SELECT 1 FROM Especialidades WHERE IdEspecialidad = ?", specialty_id).fetchone():
            raise ValueError("La especialidad seleccionada no existe.")
        if cursor.execute(
            "SELECT 1 FROM ListaEspera WHERE IdPaciente = ? AND IdEspecialidad = ?",
            patient_id,
            specialty_id,
        ).fetchone():
            raise ValueError("Ya estás en la lista de espera de esa especialidad.")
        cursor.execute(
            """
            INSERT INTO ListaEspera (IdPaciente, IdEspecialidad, Prioridad, FechaSolicitud)
            VALUES (?, ?, 2, GETDATE())
            """,
            patient_id,
            specialty_id,
        )
        connection.commit()


def list_entries(patient_id=None):
    query = """
    SELECT l.IdLista, l.IdPaciente, p.Nombres, p.Apellidos, e.Nombre AS Especialidad,
           l.Prioridad, l.FechaSolicitud
    FROM ListaEspera l
    JOIN Pacientes p ON p.IdPaciente = l.IdPaciente
    JOIN Especialidades e ON e.IdEspecialidad = l.IdEspecialidad
    """
    params = []
    if patient_id is not None:
        query += " WHERE l.IdPaciente = ?"
        params.append(patient_id)
    query += " ORDER BY l.Prioridad ASC, l.FechaSolicitud ASC"
    with get_connection() as connection:
        rows = connection.cursor().execute(query, *params).fetchall()
    names = ("IdLista", "IdPaciente", "Nombres", "Apellidos", "Especialidad", "Prioridad", "FechaSolicitud")
    return [dict(zip(names, row)) for row in rows]


def count_for_patient(patient_id):
    with get_connection() as connection:
        row = connection.cursor().execute(
            "SELECT COUNT(*) FROM ListaEspera WHERE IdPaciente = ?",
            patient_id,
        ).fetchone()
    return row[0]


def update_priority(entry_id, priority):
    if not isinstance(priority, int) or priority not in (1, 2, 3):
        raise ValueError("La prioridad debe ser 1 (Alta), 2 (Media) o 3 (Baja).")
    with get_connection() as connection:
        cursor = connection.cursor()
        updated = cursor.execute(
            "UPDATE ListaEspera SET Prioridad = ? WHERE IdLista = ?",
            priority,
            entry_id,
        ).rowcount
        if not updated:
            raise ValueError("No se encontró la solicitud de lista de espera.")
        connection.commit()


def remove_entry(entry_id):
    with get_connection() as connection:
        cursor = connection.cursor()
        deleted = cursor.execute(
            "DELETE FROM ListaEspera WHERE IdLista = ?",
            entry_id,
        ).rowcount
        if not deleted:
            raise ValueError("No se encontró la solicitud de lista de espera.")
        connection.commit()
