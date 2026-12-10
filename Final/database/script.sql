/*
    CitaSalud - base de datos de demostracion

    ADVERTENCIA: este script elimina y vuelve a crear las tablas de
    BD_CitasMedicas. Todos los datos existentes en esas tablas se perderan.
    No lo ejecutes sobre una base con informacion que quieras conservar.

    Credenciales de demostracion:
      Administrador: admin / admin123
      Pacientes:     DNI / DNI

    Los hashes de contrasena son compatibles con Werkzeug.
*/

IF DB_ID(N'BD_CitasMedicas') IS NULL
BEGIN
    CREATE DATABASE BD_CitasMedicas;
END;
GO

USE BD_CitasMedicas;
GO

SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'dbo.Notificaciones', N'U') IS NOT NULL
        DROP TABLE dbo.Notificaciones;
    IF OBJECT_ID(N'dbo.ListaEspera', N'U') IS NOT NULL
        DROP TABLE dbo.ListaEspera;
    IF OBJECT_ID(N'dbo.Citas', N'U') IS NOT NULL
        DROP TABLE dbo.Citas;
    IF OBJECT_ID(N'dbo.Usuarios', N'U') IS NOT NULL
        DROP TABLE dbo.Usuarios;
    IF OBJECT_ID(N'dbo.Pacientes', N'U') IS NOT NULL
        DROP TABLE dbo.Pacientes;
    IF OBJECT_ID(N'dbo.Especialidades', N'U') IS NOT NULL
        DROP TABLE dbo.Especialidades;

    CREATE TABLE dbo.Especialidades (
        IdEspecialidad INT IDENTITY(1,1) NOT NULL,
        Nombre NVARCHAR(100) NOT NULL,
        Descripcion NVARCHAR(255) NOT NULL,
        CONSTRAINT PK_Especialidades PRIMARY KEY (IdEspecialidad),
        CONSTRAINT UQ_Especialidades_Nombre UNIQUE (Nombre)
    );

    CREATE TABLE dbo.Pacientes (
        IdPaciente INT IDENTITY(1,1) NOT NULL,
        DNI VARCHAR(15) NOT NULL,
        Nombres NVARCHAR(100) NOT NULL,
        Apellidos NVARCHAR(100) NOT NULL,
        Telefono VARCHAR(20) NOT NULL,
        Correo VARCHAR(100) NOT NULL,
        CONSTRAINT PK_Pacientes PRIMARY KEY (IdPaciente),
        CONSTRAINT UQ_Pacientes_DNI UNIQUE (DNI),
        CONSTRAINT CK_Pacientes_DNI CHECK (LEN(LTRIM(RTRIM(DNI))) BETWEEN 8 AND 15),
        CONSTRAINT CK_Pacientes_Correo CHECK (Correo LIKE '%_@_%._%')
    );

    CREATE TABLE dbo.Usuarios (
        IdUsuario INT IDENTITY(1,1) NOT NULL,
        Usuario VARCHAR(50) NOT NULL,
        Clave VARCHAR(255) NOT NULL,
        Rol VARCHAR(20) NOT NULL,
        Estado BIT NOT NULL CONSTRAINT DF_Usuarios_Estado DEFAULT (1),
        IdPaciente INT NULL,
        CONSTRAINT PK_Usuarios PRIMARY KEY (IdUsuario),
        CONSTRAINT UQ_Usuarios_Usuario UNIQUE (Usuario),
        CONSTRAINT CK_Usuarios_Rol CHECK (Rol IN ('Paciente', 'Administrador')),
        CONSTRAINT FK_Usuarios_Pacientes FOREIGN KEY (IdPaciente)
            REFERENCES dbo.Pacientes (IdPaciente)
    );

    CREATE UNIQUE INDEX UX_Usuarios_IdPaciente
        ON dbo.Usuarios (IdPaciente)
        WHERE IdPaciente IS NOT NULL;

    CREATE TABLE dbo.Citas (
        IdCita INT IDENTITY(1,1) NOT NULL,
        IdPaciente INT NOT NULL,
        IdEspecialidad INT NOT NULL,
        Fecha DATE NOT NULL,
        Hora TIME(0) NOT NULL,
        Estado VARCHAR(20) NOT NULL CONSTRAINT DF_Citas_Estado DEFAULT ('Programada'),
        CONSTRAINT PK_Citas PRIMARY KEY (IdCita),
        CONSTRAINT FK_Citas_Pacientes FOREIGN KEY (IdPaciente)
            REFERENCES dbo.Pacientes (IdPaciente),
        CONSTRAINT FK_Citas_Especialidades FOREIGN KEY (IdEspecialidad)
            REFERENCES dbo.Especialidades (IdEspecialidad),
        CONSTRAINT CK_Citas_Estado CHECK (
            Estado IN ('Programada', 'Confirmada', 'Completada', 'Cancelada', 'Ausente')
        ),
        CONSTRAINT CK_Citas_Hora CHECK (
            Hora >= '08:00:00'
            AND Hora <= '16:30:00'
            AND DATEPART(MINUTE, Hora) IN (0, 30)
        )
    );

    CREATE INDEX IX_Citas_Paciente_Fecha
        ON dbo.Citas (IdPaciente, Fecha, Hora)
        INCLUDE (Estado, IdEspecialidad);
    CREATE INDEX IX_Citas_Especialidad_Fecha_Hora
        ON dbo.Citas (IdEspecialidad, Fecha, Hora)
        INCLUDE (Estado, IdPaciente);

    CREATE TABLE dbo.ListaEspera (
        IdLista INT IDENTITY(1,1) NOT NULL,
        IdPaciente INT NOT NULL,
        IdEspecialidad INT NOT NULL,
        Prioridad TINYINT NOT NULL CONSTRAINT DF_ListaEspera_Prioridad DEFAULT (2),
        FechaSolicitud DATETIME2(0) NOT NULL CONSTRAINT DF_ListaEspera_Fecha DEFAULT (SYSDATETIME()),
        CONSTRAINT PK_ListaEspera PRIMARY KEY (IdLista),
        CONSTRAINT FK_ListaEspera_Pacientes FOREIGN KEY (IdPaciente)
            REFERENCES dbo.Pacientes (IdPaciente),
        CONSTRAINT FK_ListaEspera_Especialidades FOREIGN KEY (IdEspecialidad)
            REFERENCES dbo.Especialidades (IdEspecialidad),
        CONSTRAINT UQ_ListaEspera_Paciente_Especialidad
            UNIQUE (IdPaciente, IdEspecialidad),
        CONSTRAINT CK_ListaEspera_Prioridad CHECK (Prioridad IN (1, 2, 3))
    );

    CREATE INDEX IX_ListaEspera_Especialidad_Prioridad
        ON dbo.ListaEspera (IdEspecialidad, Prioridad, FechaSolicitud, IdLista)
        INCLUDE (IdPaciente);

    CREATE TABLE dbo.Notificaciones (
        IdNotificacion INT IDENTITY(1,1) NOT NULL,
        IdPaciente INT NOT NULL,
        Tipo NVARCHAR(25) NOT NULL CONSTRAINT DF_Notificaciones_Tipo DEFAULT (N'General'),
        Canal VARCHAR(20) NOT NULL CONSTRAINT DF_Notificaciones_Canal DEFAULT ('Sistema'),
        FechaEnvio DATETIME2(0) NOT NULL CONSTRAINT DF_Notificaciones_Fecha DEFAULT (SYSDATETIME()),
        Estado VARCHAR(20) NOT NULL CONSTRAINT DF_Notificaciones_Estado DEFAULT ('Registrada'),
        Mensaje NVARCHAR(255) NOT NULL,
        IdCita INT NULL,
        CONSTRAINT PK_Notificaciones PRIMARY KEY (IdNotificacion),
        CONSTRAINT FK_Notificaciones_Pacientes FOREIGN KEY (IdPaciente)
            REFERENCES dbo.Pacientes (IdPaciente),
        CONSTRAINT FK_Notificaciones_Citas FOREIGN KEY (IdCita)
            REFERENCES dbo.Citas (IdCita),
        CONSTRAINT CK_Notificaciones_Tipo CHECK (
            Tipo IN (N'General', N'Recordatorio', N'Confirmación', N'Reprogramación', N'Cancelación')
        ),
        CONSTRAINT CK_Notificaciones_Canal CHECK (Canal IN ('Sistema', 'Correo', 'SMS')),
        CONSTRAINT CK_Notificaciones_Estado CHECK (Estado IN ('Registrada', 'Enviada', 'Error'))
    );

    CREATE INDEX IX_Notificaciones_Paciente_Fecha
        ON dbo.Notificaciones (IdPaciente, FechaEnvio DESC)
        INCLUDE (Tipo, Canal, Estado, Mensaje, IdCita);
    CREATE INDEX IX_Notificaciones_Cita_Tipo_Fecha
        ON dbo.Notificaciones (IdCita, Tipo, FechaEnvio);

    INSERT INTO dbo.Especialidades (Nombre, Descripcion)
    VALUES
        (N'Medicina General', N'Atencion primaria y evaluacion integral.'),
        (N'Pediatría', N'Atencion integral de salud para ninas y ninos.'),
        (N'Odontología', N'Prevencion y cuidado de la salud bucal.'),
        (N'Ginecología', N'Atencion integral de salud de la mujer.'),
        (N'Cardiología', N'Evaluacion y cuidado cardiovascular.');

    INSERT INTO dbo.Pacientes (DNI, Nombres, Apellidos, Telefono, Correo)
    VALUES
        ('70000001', N'Juan', N'Pérez Gómez', '900000001', 'paciente01@example.test'),
        ('70000002', N'María Fernanda', N'Rojas Díaz', '900000002', 'paciente02@example.test'),
        ('70000003', N'Carlos Alberto', N'Huamán Silva', '900000003', 'paciente03@example.test'),
        ('70000004', N'Lucía', N'Torres Mendoza', '900000004', 'paciente04@example.test'),
        ('70000005', N'Diego Alonso', N'Flores Vargas', '900000005', 'paciente05@example.test'),
        ('70000006', N'Valeria', N'Castro Paredes', '900000006', 'paciente06@example.test'),
        ('70000007', N'José Miguel', N'Ramos Cárdenas', '900000007', 'paciente07@example.test'),
        ('70000008', N'Camila', N'Vega Salazar', '900000008', 'paciente08@example.test'),
        ('70000009', N'Andrés', N'Castillo Medina', '900000009', 'paciente09@example.test'),
        ('70000010', N'Daniela', N'Chávez Romero', '900000010', 'paciente10@example.test'),
        ('70000011', N'Luis Enrique', N'Navarro Soto', '900000011', 'paciente11@example.test'),
        ('70000012', N'Paola', N'Reyes Aguilar', '900000012', 'paciente12@example.test'),
        ('70000013', N'Mateo', N'Cabrera León', '900000013', 'paciente13@example.test'),
        ('70000014', N'Sofía', N'Ponce Herrera', '900000014', 'paciente14@example.test'),
        ('70000015', N'Gabriel', N'Molina Espinoza', '900000015', 'paciente15@example.test'),
        ('70000016', N'Elena', N'Vargas Quispe', '900000016', 'paciente16@example.test'),
        ('70000017', N'Sebastián', N'Ortiz Luna', '900000017', 'paciente17@example.test'),
        ('70000018', N'Andrea', N'Medina Campos', '900000018', 'paciente18@example.test'),
        ('70000019', N'Nicolás', N'Flores Rivas', '900000019', 'paciente19@example.test'),
        ('70000020', N'Valentina', N'Silva Córdova', '900000020', 'paciente20@example.test');

    INSERT INTO dbo.Usuarios (Usuario, Clave, Rol, Estado, IdPaciente)
    VALUES (
        'admin',
        'scrypt:32768:8:1$lSAhKrcHZaOxOgDU$41f8dc84efaab6f974e72f4cae76e1d853cd50cdfd81adace356bafd07121ffb938c9944a662af990a618c750ae632745fee9aaf9c03d40bbb175d8b6359cb6b',
        'Administrador',
        1,
        NULL
    );

    INSERT INTO dbo.Usuarios (Usuario, Clave, Rol, Estado, IdPaciente)
    SELECT cuentas.DNI, cuentas.Clave, 'Paciente', 1, p.IdPaciente
    FROM (VALUES
        ('70000001', 'scrypt:32768:8:1$gO6H5QygkdXlyMOu$4f2173a71b8ab21ffea22ebe1fbf04fef90033d1809b5cff4f3251f9b413e202726f1216fe5e96cc6f4d4775dc8b54c046cce4beaf1d3967ca8e0f7cf592e44f'),
        ('70000002', 'scrypt:32768:8:1$ba0aLLUkVRVpohr9$2f018c441b09c6c1e66574d8b6058805e479da5093584c9d04f6ea5fb2397479d03015538897ed680c14fdf0d4764d47bcbfcc2882025c6fdf832cd666dbe84c'),
        ('70000003', 'scrypt:32768:8:1$hIHYxGCsqx4k2GjS$bfd3ea3a1fee10516d7663d42aac4816c8d8628d727cb7bf5bb200192ef318e0370ac5fcd40bd240228bcf2fc3d774ebf833d674c1758eb6c91082093b1ff350'),
        ('70000004', 'scrypt:32768:8:1$V7pMtPW5pIKjBGPs$03fc9d65784cdf9fce4734cd4bc2a04b336b4b2d0a6f28b4dea2878cae92746581f46f71f31dd429a779c6659b3e35d2245b0d7d47179a09f6fe9723e9717399'),
        ('70000005', 'scrypt:32768:8:1$GjtOINUKWbIEYyxa$964320099e43f572b1e5e2cb9d9aabfde14ce838e23828406f929a08d4f2faa7ab0312bd26e2ac2ebe17801b87c7d2fd656ac6bfb00f99ebd373170ab26d6c68'),
        ('70000006', 'scrypt:32768:8:1$fyA40ni1yT7vd9zf$9783db5a100a6a3784ad50e743202a82d6de7267d42a4f6577d2bf7ad8068abc93481305281f2aede4be2ee641f007856d2368d2cf5022387dce06d937b56df4'),
        ('70000007', 'scrypt:32768:8:1$Wpr9hN1u34QVUxWp$f4b479b0322446a143f8f1d50d801b7da1fbbcf9956936ea1e5c21e728d98ab03bd65066f24d4ef50e3ccb2eac4461b9357ce382db1534490c245128088c0b18'),
        ('70000008', 'scrypt:32768:8:1$fSA4ZHc0EqctzYNe$f597e0bc30283bdbfc5c05d8cb90df4df3b93486144bc9b6880700914cc7195af82238eb5c573a0565b8001c5cd28102c70c3fd84b8869e83fede0b52bcc1f88'),
        ('70000009', 'scrypt:32768:8:1$0dJhQ94Jdc8gk35G$fc4e2bb242461c56954ae900cc80beabde676bbe02bd6daac590ec557de2981e147c67d5d9a2e153aaab9ce9a49b37a383c81c7bcd820409cba762432833a539'),
        ('70000010', 'scrypt:32768:8:1$bI1xiBOnnBQcKFpS$fe5477e9714a3f19482973f50322d486285fbbb4a15caaac794d5fe7f2662b551d0092c1896102fb36cad74bf24205ecfbbbc5c9291d70d04707b469c9df17b2'),
        ('70000011', 'scrypt:32768:8:1$qekUbLd0jHfzoixC$9150b9f446f70fbef8f1353b3da73c9b07dbc67da2a54e04fa4fd7c5be4458f6db106450928be7512d682a6aa3dc54ff2b3a1e202309f2067d9aceef81872e58'),
        ('70000012', 'scrypt:32768:8:1$fASSxK3jM4BGtrn2$33069078321dbc608d63de9f7ed1148594a8d8ab1ce053a1072ef1b1a7b63ff7b8c991899cf253e7a19500c61fdecb2923a760891c3b90510a2f660f6e56416b'),
        ('70000013', 'scrypt:32768:8:1$yZq9h0uFvfg2dLEw$76cefbb9769bb0c483e49829e9d67e995e8a06caec48ac926d5d61d5f4304f87d32fdbf2e2b787e07be3975a5c5951e24ecee9a747fc5b80b99d3ac7cf1cd46f'),
        ('70000014', 'scrypt:32768:8:1$ZYaisvrNAC50qol4$50863b65b65ba986cd43819999fd8956ed4857d86da3d418084bda2269c95443ad839593c4e742f9ad3a99ed5cf9757cb8440345808272a718ab19c4ce4d4f8b'),
        ('70000015', 'scrypt:32768:8:1$WUMtQGybugTyUknV$4e9b8ea12362f9bd1abb80147154abea28573754e6b246a0f8ca2cd1fcc57758e28054e9abac815cd76eaeb04904972f034e4f051e9d56e39f900145369c6a56'),
        ('70000016', 'scrypt:32768:8:1$uUKDwUM4ah3pMWQK$3b5285899e575d16c247b4721d167196aeaa96cf35742004f2338fd18d63af47c7db8a2b1dbdb6ebf3dab3755ac996660bf509bd7af7a3c7b13338ccc1e15fbf'),
        ('70000017', 'scrypt:32768:8:1$866w09tcdpIU43Wx$9360c65adfc3a053b2dfb5d640baffe867df84949e01b4ac19884040610fb162b3c94a610ad706b1ca900ffc40f11930b3ac4fcf670bf82dd890afef2cc2c2e8'),
        ('70000018', 'scrypt:32768:8:1$OjqpdGADBPU8nycX$c38cbe5ae46a3760c2ebf2835ee9b364addfca7398bb288b62d2806d3e5809aae0d6d2321ea80135d8df33721f52628d64168688c824114323a8fb38819b0ce9'),
        ('70000019', 'scrypt:32768:8:1$IL1EIsruZsvsANul$456bef26eb54040eb9a3a59e7568504d4838e911a54c02a5fa5d98bf591fe9c96b6ec6db2a5447c7f859aba6fee2c82a46c36df05f8d4ff6f7f6c1bdd8811be1'),
        ('70000020', 'scrypt:32768:8:1$mLILwFndpxhIhrLk$47c24bece30ef90779bf3e8f63aaf0b1a761a2fa8155ff84836f0d56afb6d9a3195e691c8f4895fd2fd6585542a8ed0b083adc50d33aa7a80edd326bc8e83774')
    ) AS cuentas(DNI, Clave)
    JOIN dbo.Pacientes p ON p.DNI = cuentas.DNI;

    DECLARE @CitasDemo TABLE (
        DNI VARCHAR(15) NOT NULL,
        Especialidad NVARCHAR(100) NOT NULL,
        DiaOffset INT NOT NULL,
        Hora TIME(0) NOT NULL,
        Estado VARCHAR(20) NOT NULL
    );

    INSERT INTO @CitasDemo (DNI, Especialidad, DiaOffset, Hora, Estado)
    VALUES
        ('70000001', N'Medicina General', 1, '08:00', 'Programada'),
        ('70000002', N'Pediatría', 1, '08:30', 'Programada'),
        ('70000003', N'Odontología', 2, '09:00', 'Programada'),
        ('70000004', N'Ginecología', 2, '09:30', 'Programada'),
        ('70000005', N'Cardiología', 3, '10:00', 'Programada'),
        ('70000006', N'Medicina General', 3, '10:30', 'Programada'),
        ('70000007', N'Pediatría', 4, '11:00', 'Programada'),
        ('70000008', N'Odontología', 4, '11:30', 'Programada'),
        ('70000009', N'Ginecología', 5, '12:00', 'Programada'),
        ('70000010', N'Cardiología', 5, '12:30', 'Programada'),
        ('70000011', N'Medicina General', 6, '13:00', 'Programada'),
        ('70000012', N'Pediatría', 6, '13:30', 'Programada'),
        ('70000013', N'Odontología', 7, '14:00', 'Programada'),
        ('70000014', N'Ginecología', 8, '14:30', 'Programada'),
        ('70000015', N'Cardiología', 9, '15:00', 'Programada'),

        ('70000016', N'Medicina General', 1, '09:00', 'Confirmada'),
        ('70000017', N'Pediatría', 2, '10:00', 'Confirmada'),
        ('70000018', N'Odontología', 3, '11:00', 'Confirmada'),
        ('70000019', N'Ginecología', 4, '12:00', 'Confirmada'),
        ('70000020', N'Cardiología', 5, '13:00', 'Confirmada'),
        ('70000001', N'Pediatría', 6, '14:00', 'Confirmada'),
        ('70000002', N'Odontología', 7, '15:00', 'Confirmada'),
        ('70000003', N'Ginecología', 8, '08:00', 'Confirmada'),
        ('70000004', N'Cardiología', 9, '09:00', 'Confirmada'),
        ('70000005', N'Medicina General', 10, '10:00', 'Confirmada'),

        ('70000006', N'Medicina General', -1, '08:00', 'Completada'),
        ('70000007', N'Pediatría', -2, '09:00', 'Completada'),
        ('70000008', N'Odontología', -3, '10:00', 'Completada'),
        ('70000009', N'Ginecología', -4, '11:00', 'Completada'),
        ('70000010', N'Cardiología', -5, '12:00', 'Completada'),
        ('70000011', N'Medicina General', -6, '13:00', 'Completada'),
        ('70000012', N'Pediatría', -7, '14:00', 'Completada'),
        ('70000013', N'Odontología', -8, '15:00', 'Completada'),
        ('70000014', N'Ginecología', -9, '16:00', 'Completada'),
        ('70000015', N'Cardiología', -10, '16:30', 'Completada'),

        ('70000016', N'Medicina General', 0, '15:00', 'Cancelada'),
        ('70000017', N'Pediatría', -1, '15:30', 'Cancelada'),
        ('70000018', N'Odontología', -2, '16:00', 'Cancelada'),
        ('70000019', N'Ginecología', -3, '16:30', 'Cancelada'),
        ('70000020', N'Cardiología', -4, '15:00', 'Cancelada'),

        ('70000001', N'Medicina General', -1, '16:00', 'Ausente'),
        ('70000002', N'Pediatría', -2, '16:30', 'Ausente'),
        ('70000003', N'Odontología', -3, '08:00', 'Ausente'),
        ('70000004', N'Ginecología', -4, '09:00', 'Ausente'),
        ('70000005', N'Cardiología', -5, '10:00', 'Ausente');

    INSERT INTO dbo.Citas (IdPaciente, IdEspecialidad, Fecha, Hora, Estado)
    SELECT
        p.IdPaciente,
        e.IdEspecialidad,
        DATEADD(DAY, demo.DiaOffset, CONVERT(DATE, GETDATE())),
        demo.Hora,
        demo.Estado
    FROM @CitasDemo demo
    JOIN dbo.Pacientes p ON p.DNI = demo.DNI
    JOIN dbo.Especialidades e ON e.Nombre = demo.Especialidad;

    DECLARE @ListaEsperaDemo TABLE (
        DNI VARCHAR(15) NOT NULL,
        Especialidad NVARCHAR(100) NOT NULL,
        Prioridad TINYINT NOT NULL,
        DiasAtras INT NOT NULL
    );

    INSERT INTO @ListaEsperaDemo (DNI, Especialidad, Prioridad, DiasAtras)
    VALUES
        ('70000001', N'Cardiología', 1, 10),
        ('70000002', N'Ginecología', 1, 9),
        ('70000003', N'Pediatría', 1, 8),
        ('70000004', N'Medicina General', 2, 7),
        ('70000005', N'Odontología', 2, 6),
        ('70000006', N'Ginecología', 2, 5),
        ('70000007', N'Cardiología', 2, 4),
        ('70000008', N'Ginecología', 3, 3),
        ('70000009', N'Pediatría', 3, 2),
        ('70000010', N'Medicina General', 3, 1);

    INSERT INTO dbo.ListaEspera (IdPaciente, IdEspecialidad, Prioridad, FechaSolicitud)
    SELECT
        p.IdPaciente,
        e.IdEspecialidad,
        demo.Prioridad,
        DATEADD(DAY, -demo.DiasAtras, SYSDATETIME())
    FROM @ListaEsperaDemo demo
    JOIN dbo.Pacientes p ON p.DNI = demo.DNI
    JOIN dbo.Especialidades e ON e.Nombre = demo.Especialidad;

    DECLARE @NotificacionesDemo TABLE (
        DNI VARCHAR(15) NOT NULL,
        Tipo NVARCHAR(25) NOT NULL,
        EstadoCita VARCHAR(20) NOT NULL,
        DiasAtras INT NOT NULL,
        EstadoNotificacion VARCHAR(20) NOT NULL,
        Mensaje NVARCHAR(255) NOT NULL
    );

    INSERT INTO @NotificacionesDemo
        (DNI, Tipo, EstadoCita, DiasAtras, EstadoNotificacion, Mensaje)
    VALUES
        ('70000001', N'Recordatorio', 'Programada', 1, 'Enviada', N'Recordatorio: cita médica próxima.'),
        ('70000002', N'Recordatorio', 'Programada', 1, 'Enviada', N'Recordatorio: cita pediátrica próxima.'),
        ('70000003', N'Recordatorio', 'Programada', 2, 'Registrada', N'Recordatorio: revisa la fecha de tu cita.'),
        ('70000004', N'Recordatorio', 'Programada', 2, 'Enviada', N'Recordatorio: tienes una cita próxima.'),
        ('70000005', N'Recordatorio', 'Programada', 3, 'Registrada', N'Recordatorio: confirma los detalles de tu cita.'),

        ('70000016', N'Confirmación', 'Confirmada', 1, 'Enviada', N'Confirmación: tu asistencia quedó registrada.'),
        ('70000017', N'Confirmación', 'Confirmada', 1, 'Enviada', N'Confirmación: tu cita está confirmada.'),
        ('70000018', N'Confirmación', 'Confirmada', 2, 'Registrada', N'Confirmación: revisa los datos de tu cita.'),
        ('70000019', N'Confirmación', 'Confirmada', 2, 'Enviada', N'Confirmación: te esperamos en el establecimiento.'),
        ('70000020', N'Confirmación', 'Confirmada', 3, 'Enviada', N'Confirmación: asistencia registrada correctamente.'),

        ('70000006', N'Reprogramación', 'Programada', 1, 'Enviada', N'Reprogramación: se actualizó el horario de tu cita.'),
        ('70000007', N'Reprogramación', 'Programada', 2, 'Registrada', N'Reprogramación: consulta el nuevo horario asignado.'),
        ('70000008', N'Reprogramación', 'Programada', 2, 'Enviada', N'Reprogramación: tu cita tiene una nueva fecha.'),
        ('70000009', N'Reprogramación', 'Programada', 3, 'Registrada', N'Reprogramación: revisa los detalles actualizados.'),
        ('70000010', N'Reprogramación', 'Programada', 3, 'Enviada', N'Reprogramación: se reasignó tu turno.'),

        ('70000016', N'Cancelación', 'Cancelada', 0, 'Enviada', N'Cancelación: la cita fue cancelada.'),
        ('70000017', N'Cancelación', 'Cancelada', 1, 'Enviada', N'Cancelación: el horario quedó disponible.'),
        ('70000018', N'Cancelación', 'Cancelada', 2, 'Registrada', N'Cancelación: se registró la baja de la cita.'),
        ('70000019', N'Cancelación', 'Cancelada', 3, 'Enviada', N'Cancelación: tu reserva ya no está activa.'),
        ('70000020', N'Cancelación', 'Cancelada', 4, 'Registrada', N'Cancelación: se actualizó el estado de la cita.');

    INSERT INTO dbo.Notificaciones
        (IdPaciente, Tipo, Canal, FechaEnvio, Estado, Mensaje, IdCita)
    SELECT
        p.IdPaciente,
        demo.Tipo,
        'Sistema',
        DATEADD(DAY, -demo.DiasAtras, SYSDATETIME()),
        demo.EstadoNotificacion,
        demo.Mensaje,
        cita.IdCita
    FROM @NotificacionesDemo demo
    JOIN dbo.Pacientes p ON p.DNI = demo.DNI
    CROSS APPLY (
        SELECT TOP (1) c.IdCita
        FROM dbo.Citas c
        WHERE c.IdPaciente = p.IdPaciente
          AND c.Estado = demo.EstadoCita
        ORDER BY c.Fecha DESC, c.Hora DESC
    ) cita;

    COMMIT TRANSACTION;
    PRINT N'Base de demostración creada. Se cargaron 20 pacientes, 45 citas, 10 solicitudes de espera y 20 notificaciones.';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
