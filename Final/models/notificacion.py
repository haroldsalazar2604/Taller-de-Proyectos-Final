from database.conexion import get_connection


def create(patient_id, channel, message, appointment_id=None, notification_type="General"):
    with get_connection() as connection:
        connection.cursor().execute(
            """
            INSERT INTO Notificaciones
                (IdPaciente, Canal, FechaEnvio, Estado, Mensaje, IdCita, Tipo)
            VALUES (?, ?, GETDATE(), 'Registrada', ?, ?, ?)
            """,
            patient_id,
            channel,
            message,
            appointment_id,
            notification_type,
        )
        connection.commit()


def list_for_patient(patient_id, limit=20):
    limit_clause = "TOP (?) " if limit is not None else ""
    query = f"""
        SELECT {limit_clause}
               n.IdNotificacion, n.Tipo, n.Canal, n.FechaEnvio, n.Estado,
               n.Mensaje, n.IdCita, c.Fecha, c.Hora, e.Nombre
        FROM Notificaciones n
        LEFT JOIN Citas c ON c.IdCita = n.IdCita
        LEFT JOIN Especialidades e ON e.IdEspecialidad = c.IdEspecialidad
        WHERE n.IdPaciente = ?
        ORDER BY n.FechaEnvio DESC, n.IdNotificacion DESC
    """
    params = (limit, patient_id) if limit is not None else (patient_id,)
    with get_connection() as connection:
        rows = connection.cursor().execute(
            query,
            *params,
        ).fetchall()
    names = (
        "IdNotificacion",
        "Tipo",
        "Canal",
        "FechaEnvio",
        "Estado",
        "Mensaje",
        "IdCita",
        "FechaCita",
        "HoraCita",
        "Especialidad",
    )
    notifications = []
    for row in rows:
        notification = dict(zip(names, row))
        prefix = f"{notification['Tipo']}: "
        if notification["Mensaje"].startswith(prefix):
            notification["Mensaje"] = notification["Mensaje"][len(prefix):]
        notifications.append(notification)
    return notifications


def create_upcoming_reminders():
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO Notificaciones
                (IdPaciente, Canal, FechaEnvio, Estado, Mensaje, IdCita, Tipo)
            SELECT c.IdPaciente, 'Sistema', GETDATE(), 'Registrada',
                   'Recordatorio: tienes una cita médica programada para mañana.',
                   c.IdCita, N'Recordatorio'
            FROM Citas c
            WHERE c.Fecha = DATEADD(day, 1, CAST(GETDATE() AS DATE))
              AND c.Estado IN ('Programada', 'Confirmada')
              AND NOT EXISTS (
                  SELECT 1 FROM Notificaciones n
                  WHERE n.IdCita = c.IdCita AND n.Tipo = N'Recordatorio'
                    AND CAST(n.FechaEnvio AS DATE) = CAST(GETDATE() AS DATE)
              )
            """
        )
        count = cursor.rowcount
        connection.commit()
        return count
