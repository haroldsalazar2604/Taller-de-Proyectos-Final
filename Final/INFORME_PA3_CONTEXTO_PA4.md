# Informe de CitaSalud PA3 y contexto para planificar PA4

**Corte del informe:** 7 de diciembre de 2026  
**Proyecto:** CitaSalud  
**Propósito:** describir el sistema PA3 a partir del código, esquema SQL, documentación y pruebas disponibles, para reutilizar este texto como contexto al analizar y planificar PA4.

> **Importante:** este informe separa las funciones implementadas de las que requieren servicios, datos o evidencia externos. No afirma que la aplicación esté desplegada públicamente, que envíe correo/SMS, que haya sido evaluada con usuarios ni que haya superado pruebas de carga.

## 1. Resumen ejecutivo

CitaSalud es una aplicación web académica para gestionar citas de un establecimiento de salud. Permite a pacientes registrarse, autenticarse, actualizar teléfono y correo, consultar y gestionar citas, inscribirse en listas de espera y revisar notificaciones internas. Los administradores pueden gestionar citas, cuentas y prioridades de espera, y consultar indicadores operativos.

La aplicación está desarrollada con Flask y Python; presenta páginas HTML renderizadas con Jinja, estilos CSS y JavaScript en el navegador; y persiste información en Microsoft SQL Server mediante `pyodbc`.

El sistema **no es una historia clínica electrónica**: no almacena diagnósticos, recetas, resultados clínicos ni notas médicas. Tampoco integra pasarela de pago, correo, SMS ni recuperación automática de contraseña.

Tras la retroalimentación docente se incorporaron al código dos vistas para cubrir funciones que faltaban en la interfaz:

- **HU04:** el paciente puede editar teléfono y correo desde **Mi perfil**.
- **HU07:** el paciente puede consultar el historial completo de avisos y recordatorios, con canal, estado y, si existe, la cita relacionada.

Estas incorporaciones mejoran la funcionalidad disponible, pero no sustituyen la trazabilidad documental completa, capturas de evidencia ni una evaluación formal.

## 2. Alcance funcional

### 2.1 Pacientes

1. **Registro**
   - El formulario solicita DNI, nombres, apellidos, teléfono y correo.
   - El correo se valida en el servidor con una comprobación básica de formato.
   - No se crea una segunda cuenta con el mismo DNI/usuario.
   - El DNI es el nombre de usuario y la contraseña inicial.
   - La contraseña se guarda como hash mediante Werkzeug; no se almacena como texto plano.
   - La creación del paciente y su cuenta se realiza en una misma operación con confirmación o rollback.

2. **Inicio y cierre de sesión**
   - Las cuentas activas pueden iniciar sesión.
   - Las cuentas bloqueadas no pueden autenticarse.
   - En cada solicitud protegida se consulta de nuevo el estado, nombre de usuario y rol; si una cuenta se bloquea, la sesión se limpia en la siguiente solicitud protegida.
   - El rol vigente también se actualiza en la sesión.
   - El cierre de sesión se realiza mediante POST protegido por token CSRF.

3. **Panel del paciente**
   - Muestra próximas citas activas, citas confirmadas, solicitudes en lista de espera y hasta cinco avisos recientes.
   - Permite ir a agendar citas, consultar todas las citas, ver el historial de notificaciones, abrir el perfil y revisar la lista de espera.

4. **Citas**
   - Permite buscar por especialidad y filtrar por estado o especialidad.
   - El paciente puede agendar, confirmar, cancelar o reprogramar citas futuras que todavía no hayan ocurrido.
   - Para reprogramar se mantiene la especialidad y se escoge una nueva fecha y hora disponible.
   - Las citas ya vencidas dejan de mostrar acciones del paciente.
   - El historial muestra citas pasadas y futuras; el panel principal solo presenta las próximas citas activas.

5. **Disponibilidad de horarios**
   - Se consultan mediante el endpoint JSON `GET /api/horarios`.
   - Se ofrecen fechas posteriores a hoy, en intervalos de 30 minutos, entre las 08:00 y las 16:30 inclusive.
   - La disponibilidad se calcula por especialidad, fecha y citas activas (`Programada` o `Confirmada`).
   - En reprogramación se excluye la propia cita del cálculo de horarios ocupados.
   - La consulta requiere una sesión de paciente. Si se proporciona un identificador de cita, el servidor valida que pertenezca a ese paciente y siga activa.
   - JavaScript actualiza el selector de horarios al cambiar especialidad o fecha.

6. **Lista de espera**
   - El paciente puede inscribirse por especialidad. No puede duplicar su solicitud en la misma especialidad.
   - Una nueva solicitud inicia con prioridad **Media**.
   - El paciente ve sus solicitudes actuales.
   - Cuando se cancela una cita futura o se reprograma liberando su horario, el sistema busca una solicitud compatible y puede asignarle el turno liberado.
   - La asignación ordena prioridad Alta, Media y Baja (valores 1, 2 y 3), después antigüedad de solicitud y finalmente identificador.
   - No se asigna el horario a quien ya tenga otra cita activa en esa misma fecha y hora.
   - Al asignar, se crea una cita `Programada`, se retira la solicitud de espera y se registra una notificación interna.

7. **Perfil**
   - El paciente autenticado puede actualizar teléfono y correo.
   - Se requieren ambos campos; teléfono admite hasta 20 caracteres y correo hasta 100, con validación básica de formato.
   - DNI, nombres y apellidos se muestran como referencia y no son editables desde esta pantalla.
   - El acceso al perfil está reservado a pacientes con un perfil asociado.

8. **Notificaciones**
   - El panel muestra los cinco avisos más recientes.
   - La página **Notificaciones** muestra el historial completo del paciente, junto con tipo, fecha de registro, canal, estado y datos de la cita relacionada cuando existen.
   - Se registran avisos de confirmación al agendar y de asignación desde lista de espera. Hay soporte de modelo/esquema para otros tipos, pero no todos los cambios de cita generan automáticamente un aviso en el código actual.
   - Los avisos y recordatorios automáticos existentes se registran dentro de la aplicación con canal `Sistema`. Esto **no significa que se hayan enviado** por correo o SMS.

### 2.2 Administradores

1. **Panel administrativo**
   - Presenta citas, usuarios, indicadores y gráficos.
   - Permite buscar citas por nombre, apellidos, DNI o especialidad, y filtrar por especialidad y estado.
   - Permite cancelar citas futuras activas. Al liberar un turno, puede ofrecerlo a la lista de espera.
   - Las acciones **Atendida** (`Completada`) y **Ausente** solo se habilitan para citas activas cuando ya llegó su fecha y hora.

2. **Gestión de usuarios**
   - El administrador puede bloquear y desbloquear cuentas de paciente.
   - No se permite bloquear cuentas administrativas.
   - Puede cambiar el rol entre `Paciente` y `Administrador` cuando se cumplen las reglas del modelo.
   - No puede cambiar su propio rol desde la interfaz.
   - No se permite retirar el último acceso administrativo activo.
   - Para asignar el rol `Paciente`, la cuenta debe tener un perfil de paciente asociado.

3. **Gestión de la lista de espera**
   - Puede ver solicitudes de todos los pacientes.
   - Puede cambiar prioridad a 1 (Alta), 2 (Media) o 3 (Baja), o retirar solicitudes.
   - La vista muestra las solicitudes ordenadas por prioridad y antigüedad.

4. **Reportes**
   - Muestra indicadores, un gráfico por especialidad y una tendencia diaria.
   - Los gráficos se dibujan como SVG con JavaScript propio; no se utiliza una biblioteca externa de gráficos.

### 2.3 Indicadores actuales

- Citas `Programada` próximas.
- Citas `Confirmada` próximas.
- Citas canceladas dentro de los últimos siete días calendario.
- Citas ausentes dentro de los últimos siete días calendario.
- Solicitudes actuales en lista de espera.
- Cantidad de citas por especialidad durante los últimos siete días.
- Cantidad de citas por fecha durante los últimos siete días.

Estos indicadores son datos funcionales/operativos de citas. **No son métricas de rendimiento de la aplicación** y no sustituyen MRO1–MRO4.

### 2.4 Recordatorios

- El comando `flask --app app generar-recordatorios` registra avisos internos para citas programadas o confirmadas del día siguiente.
- Evita volver a registrar el mismo recordatorio para una cita durante el mismo día.
- El comando debe ejecutarse manualmente o programarse con una herramienta externa, por ejemplo el Programador de tareas de Windows.
- No existe un proceso de ejecución periódica integrado que se active solo al arrancar Flask.
- No existe integración activa para correo o SMS.

## 3. Rutas principales

| Ruta | Métodos | Acceso/función |
|---|---|---|
| `/` | GET | Redirige a inicio de sesión o al panel según sesión. |
| `/login` | GET, POST | Inicio de sesión. |
| `/registro` | GET, POST | Registro de paciente. |
| `/logout` | POST | Cierre de sesión protegido. |
| `/dashboard` | GET | Panel del paciente; redirige al panel administrativo para administradores. |
| `/perfil` | GET, POST | Consulta y actualización de contacto del paciente. |
| `/notificaciones` | GET | Historial completo de notificaciones del paciente autenticado. |
| `/citas` | GET, POST | Reserva e historial de citas del paciente. |
| `/api/horarios` | GET | Consulta JSON de horarios disponibles para un paciente autenticado. |
| `/citas/<appointment_id>/accion` | POST | Confirmar, cancelar o reprogramar cita del paciente. |
| `/lista-espera` | GET, POST | Consulta/inscripción del paciente; vista global para administrador. |
| `/admin` | GET | Panel administrativo, gestión de citas y usuarios. |
| `/reportes` | GET | Indicadores administrativos. |
| `/admin/usuarios/<user_id>/estado` | POST | Bloqueo/desbloqueo de cuenta no administrativa. |
| `/admin/usuarios/<user_id>/rol` | POST | Actualización del rol, con reglas de protección. |
| `/admin/citas/<appointment_id>/estado` | POST | Marca una cita como completada o ausente, después del turno. |
| `/admin/citas/<appointment_id>/cancelar` | POST | Cancela una cita desde administración. |
| `/admin/lista-espera/<entry_id>/prioridad` | POST | Cambia prioridad de una solicitud. |
| `/admin/lista-espera/<entry_id>/eliminar` | POST | Retira una solicitud de espera. |

Las rutas POST protegidas usan el token CSRF de sesión.

## 4. Reglas de negocio relevantes

### Estados de cita

- `Programada`
- `Confirmada`
- `Completada`
- `Cancelada`
- `Ausente`

`Programada` y `Confirmada` ocupan un horario. La cancelación libera el horario. La administración puede cerrar una cita activa como `Completada` o `Ausente` únicamente después de la fecha/hora de atención.

### Horarios

- No se permite reservar para hoy ni para fechas pasadas.
- La hora debe caer entre 08:00 y 16:30 y tener minuto `00` o `30`.
- El control de disponibilidad se valida de nuevo en el servidor al guardar; no se confía solo en el selector del navegador.
- Se usan bloqueos SQL (`UPDLOCK`, `HOLDLOCK`) en puntos críticos de disponibilidad/asignación para reducir carreras de concurrencia.
- La exclusividad del horario se modela por especialidad, fecha y hora; no hay una entidad de profesional/médico asociada al turno.

### Reprogramación y espera

- Se conserva la especialidad de la cita reprogramada.
- La cita reprogramada vuelve a estado `Programada`.
- Si cambia efectivamente fecha/hora, se intenta ofrecer el horario anterior a la lista de espera.
- En una cancelación, el turno también se ofrece a la primera solicitud compatible según prioridad y antigüedad.

## 5. Arquitectura y estructura

La aplicación sigue una separación sencilla tipo MVC:

- **Controladores y configuración Flask:** [app.py](./app.py). Define rutas, validaciones de formulario, sesiones y comandos CLI.
- **Modelos/reglas de negocio:** carpeta [models/](./models/). Contiene lógica de usuarios, pacientes, citas, lista de espera y notificaciones.
- **Conexión a datos:** [database/conexion.py](./database/conexion.py). Lee variables de entorno y crea conexiones ODBC.
- **Esquema y datos de demostración:** [database/script.sql](./database/script.sql).
- **Plantillas Jinja:** carpeta [templates/](./templates/), con diseño común en `base.html`.
- **Recursos del navegador:** [static/](./static/), separados en CSS y JavaScript.
- **Pruebas automatizadas:** [tests/](./tests/).
- **Guía existente de recorrido:** [FLUJO_COMPLETO.md](./FLUJO_COMPLETO.md).

No hay un frontend SPA separado ni una API REST general: la mayoría de las pantallas se renderiza en el servidor; el endpoint de horarios es la principal respuesta JSON observada.

## 6. Herramientas, tecnologías y dependencias

### Requeridas para ejecutar

- Python **3.10 o posterior**.
- Flask `>=3.0,<4.0`.
- `pyodbc >=5.1,<6.0`.
- Microsoft SQL Server.
- Microsoft ODBC Driver 18 for SQL Server.

Las dependencias Python declaradas están en [requirements.txt](./requirements.txt). Flask aporta el entorno de plantillas Jinja, Werkzeug y Click, usados respectivamente para renderizado, hashing/seguridad y comandos CLI.

### Interfaz y recursos

- HTML y plantillas Jinja del lado servidor.
- CSS propio y JavaScript nativo, sin framework de frontend.
- Gráficos SVG creados por [static/js/dashboard.js](./static/js/dashboard.js).
- Carga de familias tipográficas e iconos desde Google Fonts/Material Symbols en [templates/base.html](./templates/base.html); esto requiere conectividad del navegador para cargar dichos recursos, con fuentes de reserva definidas.

### Herramientas de desarrollo/validación documentadas

- SQL Server Management Studio (SSMS) para ejecutar el script SQL, según el [README](./README.md).
- `unittest` de la biblioteca estándar de Python para las pruebas.
- Comando de ejecución local: `flask --app app run`.

No se fijan versiones exactas de Python, Flask o pyodbc; solo rangos mínimos/máximos en requisitos.

## 7. Base de datos

La aplicación persiste en Microsoft SQL Server, base `BD_CitasMedicas`, mediante consultas parametrizadas con `?`.

### Tablas principales

1. **Especialidades**
   - Identificador, nombre único y descripción.

2. **Pacientes**
   - Identificador, DNI único, nombres, apellidos, teléfono y correo.
   - El DNI tiene una restricción de longitud de 8 a 15 caracteres.

3. **Usuarios**
   - Usuario único, hash de contraseña, rol, estado activo/bloqueado y vínculo opcional a paciente.
   - Roles permitidos: `Paciente`, `Administrador`.
   - Índice único filtrado evita asociar más de una cuenta al mismo paciente.

4. **Citas**
   - Paciente, especialidad, fecha, hora y estado.
   - Tiene claves foráneas y restricciones sobre estados y horas de atención.
   - Índices para consultas por paciente/fecha y especialidad/fecha/hora.

5. **ListaEspera**
   - Paciente, especialidad, prioridad y fecha de solicitud.
   - Restricción única de paciente + especialidad y prioridad limitada a 1, 2 o 3.

6. **Notificaciones**
   - Paciente, tipo, canal, fecha, estado, mensaje y cita opcional.
   - Tipos admitidos por el esquema: `General`, `Recordatorio`, `Confirmación`, `Reprogramación`, `Cancelación`.
   - Canales admitidos: `Sistema`, `Correo`, `SMS`.
   - Estados admitidos: `Registrada`, `Enviada`, `Error`.
   - Que el esquema permita `Correo`, `SMS` o `Enviada` **no prueba que exista integración de envío**.

### Script de demostración

[database/script.sql](./database/script.sql) crea la base si no existe, pero elimina y vuelve a crear las tablas de demostración y carga datos. **Es destructivo**: no debe ejecutarse sobre una base cuyos datos se quieran conservar.

El conjunto de datos inicial incluye:

- 5 especialidades.
- 20 pacientes.
- 1 administrador inicial.
- 45 citas.
- 10 solicitudes de lista de espera.
- 20 notificaciones.

El script incluye credenciales iniciales de demostración (administrador y pacientes con DNI como contraseña inicial). Se omiten los valores exactos de este informe porque se compartirá con otra herramienta; consúltalos localmente en el README/script SQL solo si necesitas iniciar una demo. Cámbialas antes de cualquier despliegue.

## 8. Configuración y ejecución local

Desde PowerShell, en la carpeta del proyecto:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Después de configurar SQL Server y ODBC, ejecutar [database/script.sql](./database/script.sql) en SSMS **solo para una instalación de demostración nueva**. Configuración habitual:

```powershell
$env:SQLSERVER_SERVER = "localhost"
$env:SQLSERVER_DATABASE = "BD_CitasMedicas"
$env:SQLSERVER_USER = "usuario_sql"
$env:SQLSERVER_PASSWORD = "contraseña"
$env:FLASK_SECRET_KEY = "reemplazar-por-un-secreto-aleatorio"
flask --app app run
```

Si no se especifica usuario SQL, la conexión intenta autenticación integrada. También se puede suministrar `SQLSERVER_CONNECTION_STRING`. El código admite `SQLSERVER_DRIVER`, `SQLSERVER_ENCRYPT` y `SQLSERVER_TRUST_CERTIFICATE`; sus valores predeterminados son ODBC Driver 18, cifrado habilitado y confianza del certificado habilitada.

Comandos Flask incluidos:

```powershell
flask --app app crear-administrador
flask --app app migrar-pacientes-usuarios
flask --app app generar-recordatorios
```

- `crear-administrador`: solicita usuario y contraseña; exige una contraseña de al menos 8 caracteres.
- `migrar-pacientes-usuarios`: crea/vincula cuentas a pacientes existentes sin destruir los datos. Detecta conflictos antes de confirmar.
- `generar-recordatorios`: registra recordatorios internos para las citas de mañana.

Pruebas automatizadas:

```powershell
py -m unittest discover -s tests -v
```

## 9. Seguridad implementada y consideraciones

### Implementado en el código

- Hash de contraseñas mediante Werkzeug.
- Protección CSRF para solicitudes POST/PUT/PATCH/DELETE que reciben formularios.
- Autorización por sesión, estado de cuenta y rol.
- Los permisos administrativos se vuelven a verificar contra la base de datos en cada solicitud protegida.
- Consultas SQL parametrizadas para valores recibidos del usuario.
- Verificación de pertenencia de cita al paciente en acciones y consulta de disponibilidad.
- Validación de ventanas temporales y estados antes de confirmar/cancelar/reprogramar.
- Mensajes de error controlados para validaciones de negocio.

### Límites y medidas antes de producción

- La clave secreta predeterminada es un valor de marcador (`change-this-secret-before-deploying`); se debe configurar `FLASK_SECRET_KEY` con un valor aleatorio privado.
- `flask --app app run` utiliza el servidor de desarrollo; no debe exponerse como servidor de producción.
- Se recomienda HTTPS y configurar/verificar correctamente el cifrado y certificado de SQL Server. El valor predeterminado `TrustServerCertificate=yes` debe revisarse para un entorno productivo.
- No hay flujo implementado de recuperación de contraseña, cambio de contraseña ni verificación de correo.
- No hay proveedor real de correo/SMS ni política de reintentos de entrega.
- No se documenta un sistema de rate limiting, monitoreo, logging centralizado o auditoría administrativa completa.
- El script demo contiene credenciales iniciales conocidas; no es una configuración de producción.

## 10. Pruebas y estado de validación

Al corte de este informe, la suite se ejecutó con:

```powershell
py -m unittest discover -s tests -v
```

**Resultado registrado: 17 pruebas aprobadas.**

La cobertura existente comprueba principalmente:

- Registro con hash de contraseña, vínculo paciente/usuario y rollback cuando falla la creación de la cuenta.
- Migración de cuentas de pacientes existentes.
- Validaciones y flujos de citas: reprogramación con asignación del turno liberado, cancelación de cita vencida y niveles de prioridad.
- Limpieza de sesión bloqueada y actualización del rol antes de autorizar.
- Actualización de contacto válida, rechazo de correo inválido, persistencia parametrizada y paciente inexistente.
- Consulta del historial completo de notificaciones y presentación de datos de cita.

Las pruebas usan dobles/mocks de base de datos para no necesitar SQL Server. Por tanto, su aprobación **no equivale a una prueba de integración contra una instancia real**, ni a una prueba de carga.

## 11. Estado frente a observaciones académicas del PA3

Según la retroalimentación docente compartida:

- Se reconocieron fortalezas en el Product Backlog, criterios de aceptación Gherkin, escenarios de aceptación, métricas definidas y pantallas diseñadas.
- Se señalaron faltantes de interfaz/documentación para HU04 (edición de contacto) y HU07 (notificaciones/recordatorios). El código actual ya incorpora una pantalla de perfil para teléfono/correo y una bandeja de historial, con pruebas automatizadas.
- La trazabilidad entre historias, fichas técnicas, interfaces y capturas aún debe verificarse y documentarse en la matriz/evidencias académicas; tener una ruta en el código por sí solo no demuestra cobertura documental del 100 %.
- La evidencia docente de despliegue se tomó en entorno local y no permitió verificar públicamente la aplicación. Este informe no verifica ni publica el dominio citado en esa retroalimentación.
- No se han aportado resultados de una evaluación formal de usabilidad con participantes.
- No se han aportado resultados medidos de una prueba de carga JMeter para MRO1–MRO4.

La recomendación de usabilidad requiere aplicar un instrumento como SUS o tareas cronometradas con usuarios y registrar respuestas/observaciones. La recomendación de rendimiento requiere ejecutar pruebas controladas en un entorno disponible y registrar valores reales. **No se deben inventar resultados**. La suite funcional de 17 pruebas no mide esas dimensiones.

Los umbrales mencionados en la retroalimentación docente para contrastar MRO fueron: latencia promedio ≤ 3 s, disponibilidad ≥ 99 %, tasa de error ≤ 2 % y MTTR ≤ 30 min. Hay que mantener sus definiciones exactas y método de cálculo junto a cualquier medición.

## 12. Límites funcionales actuales

- El sistema administra reservas, pero no profesionales, consultorios, capacidad por médico ni turnos clínicos complejos.
- No guarda historia clínica ni información médica sensible aparte de la relación paciente-cita/especialidad.
- No permite pagar, emitir documentos, integrarse con seguros ni interoperar con otros sistemas de salud.
- El paciente no cambia su DNI, nombres, apellidos, usuario o contraseña desde las pantallas disponibles.
- La gestión de contacto cubre teléfono y correo, no dirección u otros datos.
- El recordatorio es un registro en la bandeja interna y su comando debe programarse externamente para automatizarse.
- No se envían notificaciones externas aunque el esquema enumere canales de correo y SMS.
- No hay evaluación SUS, resultados de usuarios, JMeter ni métricas MRO reales incluidas en el repositorio.
- No hay evidencia en este informe de despliegue público, HTTPS operativo, monitoreo o configuración productiva.

## 13. Ideas para analizar en PA4 (no son requisitos aprobados)

Estas son oportunidades posibles a discutir con el docente/equipo; no deben tratarse como alcance confirmado:

1. **Completar trazabilidad:** mapear cada HU con criterio de aceptación, ruta/pantalla, caso de prueba y evidencia.
2. **Mejorar acceso:** cambio y recuperación segura de contraseña, verificación de correo y políticas de credenciales para cuentas iniciales.
3. **Canales de notificación reales:** correo/SMS mediante proveedor, consentimiento, estado de entrega, reintentos y configuración segura.
4. **Gestión clínica ampliada:** médicos, disponibilidad individual, cupos, feriados, duración de consulta y conflictos de agenda.
5. **Operación:** migraciones de esquema no destructivas, configuración de producción, logging, monitoreo, respaldos y restauración probada.
6. **Usabilidad:** protocolo SUS/tareas, muestra justificada, resultados, hallazgos y cambios derivados.
7. **Rendimiento:** escenario JMeter reproducible, límites de carga acordados, entorno controlado y reporte con MRO1–MRO4 y evidencia.
8. **Analítica:** definir con precisión periodo, denominador y fuente de cada indicador antes de comparar resultados o fijar metas.

El alcance de PA4 debe definirse con sus propios requisitos y criterios de aceptación; no se asume que todas estas ideas se implementarán.

## 14. Documento de evaluación final compartido

El archivo [PDF de la Evaluación Final de Taller de Proyectos 2](<./EF_ASUC01585_TALLER DE PROYECTOS 2 - INGENIERÍA DE SISTEMAS E INFORMÁTICA.pdf>) corresponde a la asignatura **Taller de Proyectos 2 (ASUC01585)**, periodo **2026-20B**. Es una evaluación grupal con marco Scrum y tiempo aproximado de una semana. El documento establece cinco entregables:

1. **Producto mínimo viable (2 puntos)**
   - Explicar, desde Lean Startup, la hipótesis del proyecto.
   - Describir el MVP.
   - Definir dos métricas relevantes.

2. **Planificación del Sprint (4 puntos)**
   - Proponer el Burndown Chart del Sprint 1.
   - Describir el Kanban del primer Sprint.
   - Adjuntar capturas y enlace de la herramienta/ejecución; Trello se ofrece como ejemplo.

3. **Infraestructura tecnológica (2 puntos)**
   - Presentar un gráfico con al menos ocho categorías de infraestructura y al menos dos herramientas por categoría.
   - Explicar el propósito de cada elemento y por qué se necesita para el caso.

4. **Programación del caso de estudio (8 puntos)**
   - Entregar una ruta de Drive que contenga código y base de datos.
   - Incluir acceso al entorno donde se ejecuta la aplicación web o móvil y la vista de programación.
   - La actividad contempla seguimiento grupal durante el taller.

5. **Video de exposición grupal (4 puntos)**
   - Compartir una ruta de YouTube.
   - Mostrar el software ejecutándose y probar criterios de aceptación del MVP.
   - Registrar datos y resultados, con evidencia tanto del flujo de la aplicación como de los registros en base de datos.
   - Explicar cada caso antes de ejecutarlo e incluir pruebas de caja negra y caja blanca.
   - Incluir al menos un requisito no funcional (RNF).
   - Cada integrante presenta casos distintos; el documento también menciona seguimiento grupal.

### Competencias de la rúbrica

Además de los productos anteriores, las páginas 2–6 incluyen criterios de competencias institucionales:

- **Aprendizaje experiencial y colaborativo:** aplicar aprendizajes de la experiencia y trabajar en equipo para metas comunes.
- **Ciudadanía glocal:** valorar diversidad, actuar con ética profesional y considerar el marco legal y los contextos local/global.
- **Comunicación efectiva:** comprender y producir informes/documentación de diseño, hacer exposiciones apropiadas al público y comunicarse con escucha e interacción respetuosas.
- **Medio ambiente y sostenibilidad:** considerar procesos sostenibles y evaluar impactos ambientales de la solución.
- **Diseño y desarrollo de soluciones:** analizar necesidades y restricciones realistas (salud y seguridad pública, costo del ciclo de vida, recursos, contexto social/cultural/económico y ambiente) y diseñar soluciones que las consideren.

### Relación de estos requisitos con CitaSalud

- El código de CitaSalud es evidencia técnica para el componente de programación, pero no sustituye la carpeta/enlace de Drive, acceso al entorno, capturas ni exposición en video.
- El código existente y este informe no contienen por sí solos el artefacto Lean Startup completo, un Burndown Chart, el tablero Trello del Sprint, ni el diagrama de ocho categorías de infraestructura con dos herramientas por categoría.
- Hay pruebas automatizadas de código, pero no equivalen a los casos de aceptación grabados para el video ni muestran por sí solas registros/resultados en SQL Server.
- La evaluación pide al menos una prueba de RNF; la suite `unittest` descrita arriba no es una medición de rendimiento, disponibilidad o usabilidad.
- La retroalimentación docente compartida por separado reconoce trabajos de backlog, Gherkin y escenarios, pero señala que faltan evidencia pública del despliegue, evaluación de usabilidad con usuarios y resultados medidos de rendimiento. Esos puntos no deben confundirse con los entregables que ya están implementados en el código.
- Este PDF es una guía de **Evaluación Final de Taller de Proyectos 2**; no contiene una especificación explícita de PA4. Para planificar PA4 hacen falta la nueva consigna/rúbrica y las prioridades del equipo/docente. No se debe asumir que los requisitos de esta EF se trasladan automáticamente a PA4.

## 15. Resumen breve para pasar a otra IA

> Estoy desarrollando PA4 a partir de CitaSalud PA3, una aplicación web académica Flask/Python con SQL Server y `pyodbc`. Tiene dos roles: paciente y administrador. El paciente se registra con DNI, agenda y consulta citas, confirma/cancela/reprograma, usa lista de espera, actualiza teléfono/correo y consulta notificaciones internas. El administrador gestiona citas, usuarios y prioridades de espera, y ve indicadores de actividad. Los horarios son cada 30 minutos de 08:00 a 16:30 en fechas futuras. Al cancelar o reprogramar se puede ofrecer el espacio liberado a la lista de espera por prioridad/antigüedad. Los recordatorios solo se registran en la aplicación mediante un comando Flask que debe programarse; no hay envío real de correo/SMS ni recuperación de contraseña. El script SQL crea datos demo, pero es destructivo y reinicia tablas. Se usan sesiones Flask, hashing Werkzeug, CSRF y permisos por rol. La suite `unittest` reportó 17 pruebas aprobadas con base de datos simulada; no son pruebas de integración, usabilidad o carga. No se deben afirmar despliegue público, SUS ni MRO1–MRO4 medidos. Ayúdame a definir PA4 como una evolución realista: primero pregunta por alcance, usuarios, restricciones y criterios; distingue funcionalidades existentes de nuevas; no inventes evidencias ni resultados.
