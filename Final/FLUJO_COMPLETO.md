# Guía práctica: recorrer CitaSalud

Sigue estos pasos en orden para probar el sistema como paciente y como administrador. Cada paso indica dónde entrar, qué hacer y qué deberías ver.

## 1. Antes de abrir la página

Si todavía no has iniciado la aplicación:

1. Configura Python, SQL Server y la conexión según la sección **Configuración** del [README](README.md).
2. Si es una instalación de demostración nueva, ejecuta `database/script.sql` en SQL Server Management Studio. **Ese script borra y vuelve a crear las tablas de demostración; no lo ejecutes si necesitas conservar datos.**
3. En una terminal, desde la carpeta del proyecto, inicia el servidor:

   ```powershell
   flask --app app run
   ```

4. Abre en el navegador la dirección que indique Flask, normalmente `http://127.0.0.1:5000`.

Si ya está funcionando, empieza en el paso 2.

## 2. Prueba el registro de un paciente

1. En la pantalla de inicio de sesión, haz clic en **Regístrate**.
2. Completa DNI, teléfono, nombres, apellidos y correo. Para probar, usa un DNI nuevo que no exista en la base.
3. Haz clic en **Crear cuenta**.
4. Debes volver al inicio de sesión y ver el mensaje de registro correcto.
5. Inicia sesión con el DNI que registraste como **usuario** y también como **contraseña inicial**.

> Si ya existe el DNI, el sistema no crea otra cuenta. También puedes usar uno de los pacientes de demostración indicados más abajo.

## 3. Recorre las funciones como paciente

Después de iniciar sesión, usa el menú lateral.

### A. Inicio

En **Inicio**:

- Revisa los contadores de próximas citas, citas confirmadas y solicitudes en lista de espera.
- Mira la tabla **Mis próximas citas** y las notificaciones recientes.
- Si no tienes citas, usa **Agendar cita** para ir a la pantalla de citas.

### B. Agendar y buscar citas

1. Entra a **Mis citas**.
2. En **Agendar nueva cita**, selecciona una especialidad.
3. Elige una fecha futura (no puede ser hoy).
4. Espera a que aparezcan los horarios disponibles y selecciona uno.
5. Haz clic en **Agendar cita**.
6. Debes ver el mensaje de éxito y una cita con estado **Programada**.
7. En **Historial de citas**, prueba buscar una especialidad y filtrar por estado o especialidad. Usa **Limpiar** para quitar los filtros.

Los horarios disponibles van de 08:00 a 16:30, cada 30 minutos. Si un horario ya está reservado, no aparecerá disponible.

### C. Confirmar, reprogramar y cancelar

En **Historial de citas**, busca una cita futura:

- Si está **Programada**, haz clic en **Confirmar**. Su estado debe cambiar a **Confirmada**.
- En las acciones de esa cita, selecciona una fecha futura y un horario nuevo; haz clic en **Reprogramar**. Debe conservar la especialidad y cambiar fecha/hora.
- Haz clic en **Cancelar** y confirma el diálogo. La cita debe quedar como **Cancelada**.

Puedes cancelar sin más preparación. Para probar que el turno se reasigna a alguien en espera, primero sigue el apartado D y después cancela una cita que ocupe el horario elegido.

### D. Inscribirte en lista de espera

1. Abre **Lista de espera** desde el menú.
2. Selecciona una especialidad y haz clic en **Unirme a la lista**.
3. Verifica que aparezca en **Mis solicitudes** con prioridad **Media**.
4. Intenta inscribirte otra vez en la misma especialidad: debe avisar que ya tienes una solicitud duplicada.

Para ver la asignación automática del turno liberado, puedes hacer esta prueba con dos pacientes:

1. Deja al paciente A inscrito en una especialidad.
2. En otra sesión del navegador, inicia como paciente B y agenda para esa misma especialidad una fecha futura y un horario libre.
3. Cancela esa cita desde la cuenta B.
4. Vuelve a la cuenta A. Si no tenía otra cita en ese horario, debe aparecerle una cita **Programada**, su solicitud debe desaparecer y debe ver una notificación de asignación.

### E. Actualizar el perfil y revisar notificaciones

#### Mi perfil (HU04)

1. Abre **Mi perfil** desde el menú.
2. Comprueba que se muestran tu nombre y DNI como datos de referencia; no se pueden editar desde esta pantalla.
3. Cambia el teléfono o el correo por datos de prueba y pulsa **Guardar cambios**.
4. Debes ver el mensaje de confirmación. Recarga la página y comprueba que los datos guardados sigan ahí.
5. Si pruebas con un correo inválido o dejas un campo vacío, el sistema debe rechazar el cambio y mostrar un aviso.

#### Notificaciones (HU07)

1. Abre **Notificaciones** para consultar el historial completo. En **Inicio** solo aparecen los cinco avisos más recientes.
2. Revisa el tipo, mensaje, fecha de registro, canal y estado. Si el aviso corresponde a una cita, también debe mostrar su especialidad, fecha y hora.
3. Para generar avisos durante la prueba, agenda una cita para comprobar la confirmación. Si sigues la prueba de asignación de la sección D, revisa también el aviso creado al asignarse el turno.
4. Los recordatorios para citas del día siguiente se generan desde una terminal, no desde el menú:

   ```powershell
   flask --app app generar-recordatorios
   ```

   El comando registra avisos internos y evita duplicar el recordatorio de una misma cita en el mismo día. Requiere que la base de datos esté configurada y que existan citas activas para el día siguiente.

> Los avisos y recordatorios se registran dentro de CitaSalud; no se envían por correo ni SMS. La integración con un proveedor externo no está implementada.

Cuando termines, usa **Cerrar sesión** en la parte inferior del menú antes de cambiar de usuario.

## 4. Entra como administrador

En la instalación de demostración, el usuario inicial es `admin` y la contraseña inicial es `admin123`. 

Llegarás al **Panel administrativo**. El menú debe ofrecer **Panel**, **Lista de espera** y **Reportes**.

### A. Revisar y gestionar citas

En **Panel administrativo**:

1. Revisa los indicadores y gráficos.
2. En **Citas del establecimiento**, busca por nombre, DNI o especialidad.
3. Prueba los filtros de especialidad y estado, y luego **Limpiar**.
4. Para una cita futura, haz clic en **Cancelar** y confirma. Si hay un paciente compatible en lista de espera, el horario se le ofrecerá automáticamente.
5. Las opciones **Atendida** y **Ausente** solo aparecen cuando ya llegó la fecha y hora de una cita activa. En ese momento, prueba una de ellas; el nuevo estado aparecerá en el panel y los reportes.

> No se puede marcar una cita futura como atendida o ausente. Si estás probando antes de la hora del turno, omite ese paso y vuelve cuando haya ocurrido.

### B. Administrar cuentas

En la parte inferior del **Panel administrativo**, busca **Gestión de usuarios**:

1. Ubica una cuenta de paciente de prueba.
2. Haz clic en **Bloquear**. En la siguiente petición, esa cuenta ya no podrá continuar usando el sistema.
3. Vuelve al panel como administrador y haz clic en **Desbloquear**.
4. En el selector de rol, puedes cambiar una cuenta de paciente a administrador y guardar. Para probarlo, cierra sesión e inicia con esa cuenta; volverá al panel administrativo.
5. Si quieres devolverla a paciente, cambia el rol desde otra cuenta administradora.

No intentes cambiar tu propio rol: el sistema lo impide. Tampoco permite bloquear administradores ni retirar el último acceso administrador activo.

### C. Administrar la lista de espera

1. Abre **Lista de espera** en el menú.
2. Verás solicitudes de todos los pacientes.
3. Cambia una prioridad a `1` (Alta), `2` (Media) o `3` (Baja) y pulsa **Guardar**.
4. Comprueba que se ordenen primero las prioridades altas y, dentro de cada nivel, las solicitudes más antiguas.
5. Usa **Retirar** para eliminar una solicitud.

### D. Ver reportes

1. Abre **Reportes** desde el menú, o usa **Ver reportes** en el panel.
2. Revisa los indicadores, el gráfico por especialidad y la tendencia diaria.

Los indicadores y gráficos de actividad abarcan los últimos siete días. El contador de lista de espera muestra las solicitudes actuales.
