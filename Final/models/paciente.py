from database.conexion import get_connection


def create(cursor, fields):
    identity_column = cursor.execute(
        """
        SELECT COLUMNPROPERTY(
            OBJECT_ID('dbo.Pacientes'),
            'IdPaciente',
            'IsIdentity'
        )
        """
    ).fetchone()

    if identity_column and identity_column[0] == 0:
        next_id = cursor.execute(
            """
            SELECT COALESCE(MAX(IdPaciente), 0) + 1
            FROM dbo.Pacientes WITH (UPDLOCK, HOLDLOCK)
            """
        ).fetchone()[0]
        row = cursor.execute(
            """
            INSERT INTO Pacientes (IdPaciente, DNI, Nombres, Apellidos, Telefono, Correo)
            OUTPUT INSERTED.IdPaciente
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            next_id,
            fields["dni"],
            fields["nombres"],
            fields["apellidos"],
            fields["telefono"],
            fields["correo"],
        ).fetchone()
    else:
        row = cursor.execute(
            """
            INSERT INTO Pacientes (DNI, Nombres, Apellidos, Telefono, Correo)
            OUTPUT INSERTED.IdPaciente
            VALUES (?, ?, ?, ?, ?)
            """,
            fields["dni"],
            fields["nombres"],
            fields["apellidos"],
            fields["telefono"],
            fields["correo"],
        ).fetchone()
    if not row:
        raise RuntimeError("No se pudo obtener el identificador del paciente creado.")
    return row[0]


def get_by_id(patient_id):
    with get_connection() as connection:
        row = connection.cursor().execute(
            "SELECT IdPaciente, DNI, Nombres, Apellidos, Telefono, Correo FROM Pacientes WHERE IdPaciente = ?",
            patient_id,
        ).fetchone()
    return dict(zip(("IdPaciente", "DNI", "Nombres", "Apellidos", "Telefono", "Correo"), row)) if row else None


def update_contact(patient_id, fields):
    with get_connection() as connection:
        cursor = connection.cursor()
        updated = cursor.execute(
            "UPDATE Pacientes SET Telefono = ?, Correo = ? WHERE IdPaciente = ?",
            fields["telefono"],
            fields["correo"],
            patient_id,
        ).rowcount
        if not updated:
            raise ValueError("No se encontró el perfil de paciente.")
        connection.commit()
