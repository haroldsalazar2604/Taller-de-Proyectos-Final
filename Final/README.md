# CitaSalud

Aplicación web MVC para gestionar citas de un establecimiento de salud con Flask, JavaScript y Microsoft SQL Server.

## Requisitos

- Python 3.10 o posterior
- Microsoft SQL Server
- Microsoft ODBC Driver 18 for SQL Server

## Configuración

1. Crea y activa un entorno virtual e instala las dependencias:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Ejecuta `database/script.sql` en SQL Server Management Studio. **Es un script de demostración destructivo:** elimina y vuelve a crear las tablas de `BD_CitasMedicas` y carga datos de ejemplo. No lo ejecutes sobre una base con datos que quieras conservar.

3. Configura la conexión. Como alternativa al connection string completo, establece:

   ```powershell
   # Instancia local SQLEXPR2016; para otra instancia, cambia este valor.
   $env:SQLSERVER_SERVER = ".\SQLEXPR2016"
   $env:SQLSERVER_DATABASE = "BD_CitasMedicas"
   # Autenticación SQL opcional; sin usuario se utiliza autenticación integrada.
   $env:SQLSERVER_USER = "usuario_sql"
   $env:SQLSERVER_PASSWORD = "contraseña"
   $env:FLASK_SECRET_KEY = "reemplazar-por-un-secreto-aleatorio"
   ```

   También se puede definir `SQLSERVER_CONNECTION_STRING` con la cadena ODBC completa.

4. El script de demostración crea el administrador `admin` (contraseña inicial `admin123`) y 20 cuentas de paciente (usuario y contraseña inicial iguales al DNI). Arranca la aplicación:

   ```powershell
   flask --app app run --debug
   ```

   Los pacientes también pueden registrarse desde la pantalla de inicio. El DNI será su usuario y contraseña inicial. Para migrar una base previa sin eliminar sus datos, ejecuta después de aplicar el esquema actualizado:

   ```powershell
   flask --app app migrar-pacientes-usuarios
   ```

   La migración usa `generate_password_hash` de Werkzeug para cada DNI y no modifica las contraseñas de cuentas de paciente que ya existían.

## Funcionalidades

- Registro de pacientes e inicio/cierre de sesión con contraseñas hash y roles.
- Agendamiento, consulta, confirmación, cancelación y reprogramación.
- Las citas vencidas dejan de ofrecer acciones de paciente; las acciones de administración se habilitan al llegar la hora del turno.
- La cancelación y la reprogramación ofrecen el horario liberado a la siguiente persona compatible en lista de espera.
- Búsqueda y filtros de citas para pacientes y administradores.
- Gestión administrativa de prioridad y retiro de solicitudes de lista de espera.
- Perfil del paciente para actualizar teléfono y correo, y bandeja con historial completo de avisos y citas relacionadas.
- Horarios consultables por especialidad y fecha, en intervalos de 30 minutos entre las 08:00 y las 16:30.
- Asignación del turno cancelado al siguiente paciente en espera (prioridad Alta, Media, Baja y antigüedad).
- Indicadores administrativos con el mismo periodo de siete días; lista de espera contabilizada como valor actual.
- Recordatorios internos registrados una vez al día por cita para los turnos del día siguiente:

  ```powershell
  flask --app app generar-recordatorios
  ```

  Para ejecución automática, programa ese comando con el Programador de tareas. Los avisos se guardan en la aplicación; integrar correo/SMS requiere un proveedor externo.
- El restablecimiento automático de contraseña no está habilitado: requiere configurar un proveedor de correo y un flujo seguro de tokens de recuperación.

## Seguridad para despliegue

Configura un `FLASK_SECRET_KEY` aleatorio, usa HTTPS y revisa las opciones de cifrado del servidor SQL. El servidor de desarrollo de Flask no debe exponerse a producción.
