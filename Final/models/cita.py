from datetime import date, datetime

from database.conexion import get_connection


APPOINTMENT_SELECT = """
SELECT c.IdCita, c.IdPaciente, c.IdEspecialidad, c.Fecha, c.Hora, c.Estado,
       e.Nombre AS Especialidad, p.Nombres, p.Apellidos,
       CASE WHEN DATEADD(
           SECOND,
           DATEDIFF(SECOND, CAST('00:00:00' AS TIME), c.Hora),
           CAST(c.Fecha AS DATETIME)
       ) <= GETDATE() THEN 1 ELSE 0 END AS YaOcurrio
FROM Citas c
JOIN Especialidades e ON e.IdEspecialidad = c.IdEspecialidad
JOIN Pacientes p ON p.IdPaciente = c.IdPaciente
"""


def list_for_patient(patient_id, status=None, specialty_id=None, search=None):
    query = APPOINTMENT_SELECT + " WHERE c.IdPaciente = ?"
    params = [patient_id]
    if status in ("Programada", "Confirmada", "Cancelada", "Completada", "Ausente"):
        query += " AND c.Estado = ?"
        params.append(status)
    if specialty_id:
        query += " AND c.IdEspecialidad = ?"
        params.append(specialty_id)
    if search:
        query += " AND e.Nombre LIKE ?"
        params.append(f"%{search}%")
    query += " ORDER BY c.Fecha DESC, c.Hora DESC"
    with get_connection() as connection:
        rows = connection.cursor().execute(query, *params).fetchall()
    names = ("IdCita", "IdPaciente", "IdEspecialidad", "Fecha", "Hora", "Estado", "Especialidad")
    appointments = []
    for row in rows:
        item = dict(zip(names, row))
        item["YaOcurrio"] = bool(row.YaOcurrio)
        appointments.append(item)
    return appointments


def list_upcoming_for_patient(patient_id):
    with get_connection() as connection:
        rows = connection.cursor().execute(
            APPOINTMENT_SELECT
            + """
            WHERE c.IdPaciente = ?
              AND c.Estado IN ('Programada', 'Confirmada')
              AND (
                  c.Fecha > CAST(GETDATE() AS DATE)
                  OR (c.Fecha = CAST(GETDATE() AS DATE)
                      AND c.Hora > CONVERT(TIME(0), GETDATE()))
              )
            ORDER BY c.Fecha, c.Hora
            """,
            patient_id,
        ).fetchall()
    names = ("IdCita", "IdPaciente", "IdEspecialidad", "Fecha", "Hora", "Estado", "Especialidad")
    return [dict(zip(names, row)) for row in rows]


def list_all(status=None, specialty_id=None, search=None):
    query = APPOINTMENT_SELECT + " WHERE 1 = 1"
    params = []
    if status in ("Programada", "Confirmada", "Cancelada", "Completada", "Ausente"):
        query += " AND c.Estado = ?"
        params.append(status)
    if specialty_id:
        query += " AND c.IdEspecialidad = ?"
        params.append(specialty_id)
    if search:
        query += " AND (p.Nombres LIKE ? OR p.Apellidos LIKE ? OR p.DNI LIKE ? OR e.Nombre LIKE ?)"
        pattern = f"%{search}%"
        params.extend((pattern, pattern, pattern, pattern))
    query += " ORDER BY c.Fecha DESC, c.Hora DESC"
    with get_connection() as connection:
        rows = connection.cursor().execute(query, *params).fetchall()
    names = ("IdCita", "IdPaciente", "IdEspecialidad", "Fecha", "Hora", "Estado", "Especialidad")
    appointments = []
    for row in rows:
        item = dict(zip(names, row[:7]))
        item["Paciente"] = f"{row.Nombres} {row.Apellidos}"
        item["YaOcurrio"] = bool(row.YaOcurrio)
        appointments.append(item)
    return appointments


def list_specialties():
    with get_connection() as connection:
        rows = connection.cursor().execute(
            "SELECT IdEspecialidad, Nombre, Descripcion FROM Especialidades ORDER BY Nombre"
        ).fetchall()
    return [dict(zip(("IdEspecialidad", "Nombre", "Descripcion"), row)) for row in rows]


def _validate_slot(specialty_id, appointment_date, appointment_time):
    if not specialty_id:
        raise ValueError("Selecciona una especialidad.")
    try:
        slot_date = date.fromisoformat(appointment_date)
        slot_time = datetime.strptime(appointment_time, "%H:%M").time()
    except (TypeError, ValueError):
        raise ValueError("Selecciona una fecha y una hora válidas.")
    if slot_date <= date.today():
        raise ValueError("La fecha de la cita debe ser posterior a hoy.")
    if not (8 <= slot_time.hour <= 16 and slot_time.minute in (0, 30)):
        raise ValueError("Selecciona un horario entre las 08:00 y las 16:30, en intervalos de 30 minutos.")
    return slot_date


def available_slots(specialty_id, appointment_date, exclude_id=None):
    if not specialty_id:
        raise ValueError("Selecciona una especialidad.")
    try:
        slot_date = date.fromisoformat(appointment_date)
    except (TypeError, ValueError):
        raise ValueError("Selecciona una fecha válida.")
    if slot_date <= date.today():
        raise ValueError("La fecha de la cita debe ser posterior a hoy.")
    with get_connection() as connection:
        cursor = connection.cursor()
        if not cursor.execute("SELECT 1 FROM Especialidades WHERE IdEspecialidad = ?", specialty_id).fetchone():
            raise ValueError("La especialidad seleccionada no existe.")
        query = """
        SELECT Hora FROM Citas
        WHERE IdEspecialidad = ? AND Fecha = ?
          AND Estado IN ('Programada', 'Confirmada')
        """
        params = [specialty_id, slot_date]
        if exclude_id is not None:
            query += " AND IdCita <> ?"
            params.append(exclude_id)
        booked = {
            row.Hora.strftime("%H:%M")
            for row in cursor.execute(query, *params).fetchall()
        }
    return [
        f"{hour:02d}:{minute:02d}"
        for hour in range(8, 17)
        for minute in (0, 30)
        if f"{hour:02d}:{minute:02d}" not in booked
    ]


def get_patient_appointment_specialty(appointment_id, patient_id):
    with get_connection() as connection:
        row = connection.cursor().execute(
            """
            SELECT IdEspecialidad FROM Citas
            WHERE IdCita = ? AND IdPaciente = ? AND Estado IN ('Programada', 'Confirmada')
            """,
            appointment_id,
            patient_id,
        ).fetchone()
    return row.IdEspecialidad if row else None


def _slot_is_available(cursor, specialty_id, slot_date, slot_time, exclude_id=None):
    query = """
    SELECT 1 FROM Citas WITH (UPDLOCK, HOLDLOCK)
    WHERE IdEspecialidad = ? AND Fecha = ? AND Hora = ?
      AND Estado IN ('Programada', 'Confirmada')
    """
    params = [specialty_id, slot_date, slot_time]
    if exclude_id is not None:
        query += " AND IdCita <> ?"
        params.append(exclude_id)
    return cursor.execute(query, *params).fetchone() is None


def _assign_waitlist_patient(cursor, specialty_id, slot_date, slot_time):
    waiter = cursor.execute(
        """
        SELECT TOP 1 l.IdLista, l.IdPaciente
        FROM ListaEspera l WITH (UPDLOCK, HOLDLOCK)
        WHERE l.IdEspecialidad = ?
          AND NOT EXISTS (
              SELECT 1 FROM Citas c WITH (UPDLOCK, HOLDLOCK)
              WHERE c.IdPaciente = l.IdPaciente
                AND c.Fecha = ? AND c.Hora = ?
                AND c.Estado IN ('Programada', 'Confirmada')
          )
        ORDER BY l.Prioridad ASC, l.FechaSolicitud ASC, l.IdLista ASC
        """,
        specialty_id,
        slot_date,
        slot_time,
    ).fetchone()
    if not waiter:
        return False

    assigned_appointment_id = cursor.execute(
        """
        INSERT INTO Citas (IdPaciente, IdEspecialidad, Fecha, Hora, Estado)
        OUTPUT INSERTED.IdCita
        VALUES (?, ?, ?, ?, 'Programada')
        """,
        waiter.IdPaciente,
        specialty_id,
        slot_date,
        slot_time,
    ).fetchone()[0]
    cursor.execute("DELETE FROM ListaEspera WHERE IdLista = ?", waiter.IdLista)
    cursor.execute(
        """
        INSERT INTO Notificaciones
            (IdPaciente, Canal, FechaEnvio, Estado, Mensaje, IdCita, Tipo)
        VALUES (?, 'Sistema', GETDATE(), 'Registrada',
                'Se te asignó una cita desde la lista de espera.', ?, N'Reprogramación')
        """,
        waiter.IdPaciente,
        assigned_appointment_id,
    )
    return True


_FUTURE_APPOINTMENT_SQL = """
AND (
    Fecha > CAST(GETDATE() AS DATE)
    OR (Fecha = CAST(GETDATE() AS DATE) AND Hora > CONVERT(TIME(0), GETDATE()))
)
"""


def create_appointment(patient_id, specialty_id, appointment_date, appointment_time):
    slot_date = _validate_slot(specialty_id, appointment_date, appointment_time)
    with get_connection() as connection:
        cursor = connection.cursor()
        if not cursor.execute("SELECT 1 FROM Especialidades WHERE IdEspecialidad = ?", specialty_id).fetchone():
            raise ValueError("La especialidad seleccionada no existe.")
        if not _slot_is_available(cursor, specialty_id, slot_date, appointment_time):
            raise ValueError("Ese horario ya no está disponible. Selecciona otro.")
        appointment_id = cursor.execute(
            """
            INSERT INTO Citas (IdPaciente, IdEspecialidad, Fecha, Hora, Estado)
            OUTPUT INSERTED.IdCita
            VALUES (?, ?, ?, ?, 'Programada')
            """,
            patient_id,
            specialty_id,
            slot_date,
            appointment_time,
        ).fetchone()[0]
        connection.commit()
        return appointment_id


def change_status(appointment_id, patient_id, status):
    if not patient_id:
        raise ValueError("No se encontró el perfil de paciente.")
    if status != "Confirmada":
        raise ValueError("El estado indicado no es válido.")
    with get_connection() as connection:
        cursor = connection.cursor()
        updated = cursor.execute(
            f"""
            UPDATE Citas SET Estado = ?
            WHERE IdCita = ? AND IdPaciente = ? AND Estado = 'Programada'
            {_FUTURE_APPOINTMENT_SQL}
            """,
            status,
            appointment_id,
            patient_id,
        ).rowcount
        if not updated:
            raise ValueError("La cita no existe o ya no se puede confirmar.")
        connection.commit()


def cancel_appointment(appointment_id, patient_id):
    if not patient_id:
        raise ValueError("No se encontró el perfil de paciente.")
    _cancel_appointment(appointment_id, patient_id)


def cancel_appointment_as_admin(appointment_id):
    _cancel_appointment(appointment_id)


def _cancel_appointment(appointment_id, patient_id=None):
    with get_connection() as connection:
        cursor = connection.cursor()
        patient_filter = "AND IdPaciente = ?" if patient_id is not None else ""
        appointment = cursor.execute(
            f"""
            SELECT IdEspecialidad, Fecha, Hora FROM Citas WITH (UPDLOCK, HOLDLOCK)
            WHERE IdCita = ? {patient_filter} AND Estado IN ('Programada', 'Confirmada')
            {_FUTURE_APPOINTMENT_SQL}
            """,
            *([appointment_id, patient_id] if patient_id is not None else [appointment_id]),
        ).fetchone()
        if not appointment:
            raise ValueError("La cita no existe, ya ocurrió o ya no se puede cancelar.")
        cursor.execute("UPDATE Citas SET Estado = 'Cancelada' WHERE IdCita = ?", appointment_id)
        _assign_waitlist_patient(
            cursor,
            appointment.IdEspecialidad,
            appointment.Fecha,
            appointment.Hora,
        )
        connection.commit()


def reschedule_appointment(appointment_id, patient_id, appointment_date, appointment_time):
    with get_connection() as connection:
        cursor = connection.cursor()
        current = cursor.execute(
            f"""
            SELECT IdEspecialidad, Fecha, Hora FROM Citas WITH (UPDLOCK, HOLDLOCK)
            WHERE IdCita = ? AND IdPaciente = ? AND Estado IN ('Programada', 'Confirmada')
            {_FUTURE_APPOINTMENT_SQL}
            """,
            appointment_id,
            patient_id,
        ).fetchone()
        if not current:
            raise ValueError("La cita no existe, ya ocurrió o ya no se puede reprogramar.")
        slot_date = _validate_slot(current.IdEspecialidad, appointment_date, appointment_time)
        if not _slot_is_available(cursor, current.IdEspecialidad, slot_date, appointment_time, appointment_id):
            raise ValueError("Ese horario ya no está disponible. Selecciona otro.")
        cursor.execute(
            "UPDATE Citas SET Fecha = ?, Hora = ?, Estado = 'Programada' WHERE IdCita = ?",
            slot_date,
            appointment_time,
            appointment_id,
        )
        if current.Fecha != slot_date or current.Hora.strftime("%H:%M") != appointment_time:
            _assign_waitlist_patient(
                cursor,
                current.IdEspecialidad,
                current.Fecha,
                current.Hora,
            )
        connection.commit()


def set_admin_status(appointment_id, status):
    if status not in ("Completada", "Ausente"):
        raise ValueError("El estado indicado no es válido.")
    with get_connection() as connection:
        cursor = connection.cursor()
        appointment = cursor.execute(
            """
            SELECT Fecha, Hora, Estado,
                   CASE WHEN DATEADD(
                       SECOND,
                       DATEDIFF(SECOND, CAST('00:00:00' AS TIME), Hora),
                       CAST(Fecha AS DATETIME)
                   ) <= GETDATE() THEN 1 ELSE 0 END AS YaOcurrio
            FROM Citas WITH (UPDLOCK, HOLDLOCK)
            WHERE IdCita = ?
            """,
            appointment_id,
        ).fetchone()
        if not appointment or appointment.Estado not in ("Programada", "Confirmada"):
            raise ValueError("La cita no existe o ya no admite cambios.")
        if not appointment.YaOcurrio:
            raise ValueError("Solo puedes cerrar una cita después de su fecha y hora.")
        cursor.execute(
            "UPDATE Citas SET Estado = ? WHERE IdCita = ?",
            status,
            appointment_id,
        )
        connection.commit()


def get_dashboard_stats():
    with get_connection() as connection:
        cursor = connection.cursor()
        totals = cursor.execute(
            """
            SELECT
              (SELECT COUNT(*) FROM Citas
               WHERE Estado = 'Programada'
                 AND (
                     Fecha > CAST(GETDATE() AS DATE)
                     OR (Fecha = CAST(GETDATE() AS DATE)
                         AND Hora > CONVERT(TIME(0), GETDATE()))
                 )),
              (SELECT COUNT(*) FROM Citas
               WHERE Estado = 'Cancelada'
                 AND Fecha >= DATEADD(day, -6, CAST(GETDATE() AS DATE))
                 AND Fecha < DATEADD(day, 1, CAST(GETDATE() AS DATE))),
              (SELECT COUNT(*) FROM Citas
               WHERE Estado = 'Confirmada'
                 AND (
                     Fecha > CAST(GETDATE() AS DATE)
                     OR (Fecha = CAST(GETDATE() AS DATE)
                         AND Hora > CONVERT(TIME(0), GETDATE()))
                 )),
              (SELECT COUNT(*) FROM Citas
               WHERE Estado = 'Ausente'
                 AND Fecha >= DATEADD(day, -6, CAST(GETDATE() AS DATE))
                 AND Fecha < DATEADD(day, 1, CAST(GETDATE() AS DATE))),
              (SELECT COUNT(*) FROM ListaEspera)
            """
        ).fetchone()
        specialty_rows = cursor.execute(
            """
            SELECT e.Nombre,
                   COUNT(c.IdCita) AS Total
            FROM Especialidades e
            LEFT JOIN Citas c ON c.IdEspecialidad = e.IdEspecialidad
              AND c.Fecha >= DATEADD(day, -6, CAST(GETDATE() AS DATE))
              AND c.Fecha < DATEADD(day, 1, CAST(GETDATE() AS DATE))
            GROUP BY e.Nombre ORDER BY e.Nombre
            """
        ).fetchall()
        daily_rows = cursor.execute(
            """
            SELECT CONVERT(VARCHAR(10), Fecha, 23) AS Dia, COUNT(*) AS Total
            FROM Citas
            WHERE Fecha >= DATEADD(day, -6, CAST(GETDATE() AS DATE))
              AND Fecha < DATEADD(day, 1, CAST(GETDATE() AS DATE))
            GROUP BY Fecha ORDER BY Fecha
            """
        ).fetchall()
    return {
        "programadas": totals[0] or 0,
        "canceladas": totals[1] or 0,
        "confirmadas": totals[2] or 0,
        "ausentismo": totals[3] or 0,
        "en_espera": totals[4] or 0,
        "especialidades": [row.Nombre for row in specialty_rows],
        "por_especialidad": [row.Total or 0 for row in specialty_rows],
        "dias": [row.Dia for row in daily_rows],
        "por_dia": [row.Total for row in daily_rows],
    }
