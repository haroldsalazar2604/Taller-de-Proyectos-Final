import os
import re
import secrets
from datetime import date, timedelta
from functools import wraps

import click
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from models import cita, lista_espera, notificacion, paciente, usuario

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-before-deploying")


@app.context_processor
def date_helpers():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return {
        "today": date.today(),
        "tomorrow": (date.today() + timedelta(days=1)).isoformat(),
        "csrf_token": session["_csrf_token"],
    }


@app.before_request
def validate_csrf_token():
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("_csrf_token")
        submitted = request.form.get("_csrf_token", "")
        if not expected or not secrets.compare_digest(expected, submitted):
            abort(400, description="La solicitud expiró. Recarga la página e inténtalo de nuevo.")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Inicia sesión para continuar.", "warning")
            return redirect(url_for("login"))
        account = usuario.get_access_state(session["user_id"])
        if not account or not account["Estado"]:
            session.clear()
            flash("Tu cuenta ya no está activa. Inicia sesión o contacta al administrador.", "error")
            return redirect(url_for("login"))
        session["username"] = account["Usuario"]
        session["role"] = account["Rol"]
        session["patient_id"] = account["IdPaciente"]
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if session.get("role") != "Administrador":
            flash("No tienes permisos para acceder a esa sección.", "error")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)

    return wrapped


@app.get("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("usuario", "").strip()
        password = request.form.get("clave", "")
        account = usuario.authenticate(username, password)
        if account:
            session.clear()
            session["user_id"] = account["IdUsuario"]
            session["username"] = account["Usuario"]
            session["role"] = account["Rol"]
            session["patient_id"] = account.get("IdPaciente")
            return redirect(url_for("dashboard"))
        flash("Usuario o contraseña incorrectos, o cuenta bloqueada.", "error")
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    session.clear()
    flash("Sesión cerrada correctamente.", "success")
    return redirect(url_for("login"))


@app.route("/registro", methods=["GET", "POST"])
def registro():
    if request.method == "POST":
        fields = {
            "dni": request.form.get("dni", "").strip(),
            "nombres": request.form.get("nombres", "").strip(),
            "apellidos": request.form.get("apellidos", "").strip(),
            "telefono": request.form.get("telefono", "").strip(),
            "correo": request.form.get("correo", "").strip(),
        }
        if not all(fields.values()):
            flash("Completa todos los campos.", "error")
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", fields["correo"]):
            flash("Ingresa un correo electrónico válido.", "error")
        else:
            try:
                usuario.register_patient(fields)
                flash(
                    "Registro creado. Tu usuario y contraseña inicial son tu DNI.",
                    "success",
                )
                return redirect(url_for("login"))
            except ValueError as error:
                flash(str(error), "error")
    return render_template("registro.html")


@app.get("/dashboard")
@login_required
def dashboard():
    if session.get("role") == "Administrador":
        return redirect(url_for("admin"))
    patient_id = session.get("patient_id")
    if patient_id is None:
        flash("El usuario no tiene un perfil de paciente asociado.", "error")
        return redirect(url_for("login"))
    return render_template(
        "dashboard.html",
        appointments=cita.list_upcoming_for_patient(patient_id),
        waitlist_count=lista_espera.count_for_patient(patient_id),
        notifications=notificacion.list_for_patient(patient_id, limit=5),
        profile=paciente.get_by_id(patient_id),
    )


@app.route("/perfil", methods=["GET", "POST"])
@login_required
def patient_profile():
    if session.get("role") != "Paciente":
        return redirect(url_for("admin"))
    patient_id = session.get("patient_id")
    if not patient_id:
        flash("Tu cuenta no tiene un perfil de paciente asociado.", "error")
        return redirect(url_for("dashboard"))
    profile = paciente.get_by_id(patient_id)
    if not profile:
        flash("No se encontró tu perfil de paciente.", "error")
        return redirect(url_for("dashboard"))

    contact = {"telefono": profile["Telefono"], "correo": profile["Correo"]}
    if request.method == "POST":
        contact = {
            "telefono": request.form.get("telefono", "").strip(),
            "correo": request.form.get("correo", "").strip(),
        }
        if not all(contact.values()):
            flash("Completa el teléfono y el correo electrónico.", "error")
        elif len(contact["telefono"]) > 20 or len(contact["correo"]) > 100:
            flash("El teléfono admite hasta 20 caracteres y el correo hasta 100.", "error")
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact["correo"]):
            flash("Ingresa un correo electrónico válido.", "error")
        else:
            try:
                paciente.update_contact(patient_id, contact)
                flash("Tus datos de contacto fueron actualizados.", "success")
                return redirect(url_for("patient_profile"))
            except ValueError as error:
                flash(str(error), "error")
    return render_template("perfil.html", profile=profile, contact=contact)


@app.get("/notificaciones")
@login_required
def patient_notifications():
    if session.get("role") != "Paciente" or not session.get("patient_id"):
        return redirect(url_for("admin" if session.get("role") == "Administrador" else "dashboard"))
    return render_template(
        "notificaciones.html",
        notifications=notificacion.list_for_patient(session["patient_id"], limit=None),
    )


@app.route("/citas", methods=["GET", "POST"])
@login_required
def citas_page():
    if session.get("role") == "Administrador":
        return redirect(url_for("admin"))
    patient_id = session.get("patient_id")
    if not patient_id:
        flash("Tu cuenta no tiene un perfil de paciente asociado.", "error")
        return redirect(url_for("dashboard"))
    status_filter = request.args.get("estado", "").strip()
    specialty_filter = request.args.get("especialidad", type=int)
    search = request.args.get("buscar", "").strip()[:100]
    if request.method == "POST":
        try:
            appointment_id = cita.create_appointment(
                patient_id,
                request.form.get("especialidad", type=int),
                request.form.get("fecha", ""),
                request.form.get("hora", ""),
            )
            notificacion.create(
                patient_id,
                "Sistema",
                "Cita agendada",
                appointment_id,
                "Confirmación",
            )
            flash("Tu cita fue agendada correctamente.", "success")
            return redirect(url_for("citas_page"))
        except ValueError as error:
            flash(str(error), "error")
    return render_template(
        "citas.html",
        appointments=cita.list_for_patient(
            patient_id,
            status=status_filter,
            specialty_id=specialty_filter,
            search=search,
        ),
        specialties=cita.list_specialties(),
        filters={
            "estado": status_filter,
            "especialidad": specialty_filter,
            "buscar": search,
        },
    )


@app.get("/api/horarios")
@login_required
def api_available_slots():
    if session.get("role") != "Paciente" or not session.get("patient_id"):
        abort(403)
    appointment_id = request.args.get("cita", type=int)
    specialty_id = request.args.get("especialidad", type=int)
    if appointment_id:
        specialty_id = cita.get_patient_appointment_specialty(
            appointment_id,
            session["patient_id"],
        )
        if not specialty_id:
            abort(404)
    try:
        slots = cita.available_slots(
            specialty_id,
            request.args.get("fecha", ""),
            appointment_id,
        )
    except ValueError as error:
        return jsonify({"slots": [], "error": str(error)}), 400
    return jsonify({"slots": slots})


@app.post("/citas/<int:appointment_id>/accion")
@login_required
def appointment_action(appointment_id):
    action = request.form.get("accion")
    try:
        if action == "confirmar":
            cita.change_status(appointment_id, session.get("patient_id"), "Confirmada")
            flash("Asistencia confirmada.", "success")
        elif action == "rechazar":
            cita.cancel_appointment(appointment_id, session.get("patient_id"))
            flash("Cita cancelada. El horario quedó disponible.", "success")
        elif action == "reprogramar":
            cita.reschedule_appointment(
                appointment_id,
                session.get("patient_id"),
                request.form.get("fecha", ""),
                request.form.get("hora", ""),
            )
            flash("Cita reprogramada.", "success")
        else:
            flash("Acción no válida.", "error")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("citas_page"))


@app.route("/lista-espera", methods=["GET", "POST"])
@login_required
def waitlist_page():
    if request.method == "POST":
        try:
            if session.get("role") != "Paciente" or not session.get("patient_id"):
                raise ValueError("Solo los pacientes pueden inscribirse en la lista de espera.")
            lista_espera.join(
                session.get("patient_id"),
                request.form.get("especialidad", type=int),
            )
            flash("Te agregamos a la lista de espera.", "success")
        except ValueError as error:
            flash(str(error), "error")
        return redirect(url_for("waitlist_page"))
    return render_template(
        "lista_espera.html",
        specialties=cita.list_specialties(),
        entries=lista_espera.list_entries(
            patient_id=None if session.get("role") == "Administrador" else session.get("patient_id")
        ),
        is_admin=session.get("role") == "Administrador",
    )


@app.get("/admin")
@admin_required
def admin():
    status_filter = request.args.get("estado", "").strip()
    specialty_filter = request.args.get("especialidad", type=int)
    search = request.args.get("buscar", "").strip()[:100]
    return render_template(
        "admin.html",
        stats=cita.get_dashboard_stats(),
        users=usuario.list_users(),
        appointments=cita.list_all(
            status=status_filter,
            specialty_id=specialty_filter,
            search=search,
        ),
        specialties=cita.list_specialties(),
        filters={
            "estado": status_filter,
            "especialidad": specialty_filter,
            "buscar": search,
        },
    )


@app.get("/reportes")
@admin_required
def reportes():
    return render_template("reportes.html", stats=cita.get_dashboard_stats())


@app.post("/admin/usuarios/<int:user_id>/estado")
@admin_required
def toggle_user(user_id):
    try:
        usuario.toggle_status(user_id)
        flash("Estado de usuario actualizado.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("admin"))


@app.post("/admin/usuarios/<int:user_id>/rol")
@admin_required
def update_user_role(user_id):
    if user_id == session.get("user_id"):
        flash("No puedes cambiar tu propio rol.", "error")
        return redirect(url_for("admin"))
    try:
        usuario.update_role(user_id, request.form.get("rol", ""))
        flash("Rol actualizado.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("admin"))


@app.post("/admin/citas/<int:appointment_id>/estado")
@admin_required
def update_appointment_status(appointment_id):
    try:
        cita.set_admin_status(appointment_id, request.form.get("estado", ""))
        flash("Estado de la cita actualizado.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("admin"))


@app.post("/admin/citas/<int:appointment_id>/cancelar")
@admin_required
def cancel_admin_appointment(appointment_id):
    try:
        cita.cancel_appointment_as_admin(appointment_id)
        flash("Cita cancelada. El horario quedó disponible.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("admin"))


@app.post("/admin/lista-espera/<int:entry_id>/prioridad")
@admin_required
def update_waitlist_priority(entry_id):
    try:
        priority = request.form.get("prioridad", type=int)
        if priority is None:
            raise ValueError("Indica una prioridad válida.")
        lista_espera.update_priority(entry_id, priority)
        flash("Prioridad de lista de espera actualizada.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("waitlist_page"))


@app.post("/admin/lista-espera/<int:entry_id>/eliminar")
@admin_required
def remove_waitlist_entry(entry_id):
    try:
        lista_espera.remove_entry(entry_id)
        flash("Solicitud retirada de la lista de espera.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("waitlist_page"))


@app.cli.command("crear-administrador")
@click.option("--usuario", "username", prompt=True)
@click.password_option()
def create_admin(username, password):
    """Crea una cuenta administrativa usando la conexión configurada."""
    if len(password) < 8:
        raise click.ClickException("La contraseña debe tener al menos 8 caracteres.")
    try:
        usuario.create_admin(username.strip(), generate_password_hash(password))
    except ValueError as error:
        raise click.ClickException(str(error))
    click.echo("Cuenta de administrador creada.")


@app.cli.command("migrar-pacientes-usuarios")
def migrate_patient_accounts():
    """Crea y vincula cuentas para los pacientes que aún no las tienen."""
    try:
        result = usuario.migrate_existing_patients()
    except ValueError as error:
        raise click.ClickException(str(error))
    click.echo(
        "Migración completada: "
        f"{result['created']} cuentas creadas y {result['linked']} cuentas vinculadas."
    )


@app.cli.command("generar-recordatorios")
def generate_reminders():
    """Registra recordatorios para las citas de mañana; no envía mensajes externos."""
    count = notificacion.create_upcoming_reminders()
    click.echo(f"Recordatorios registrados: {count}")


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
