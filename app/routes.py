
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
)
from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user,
)
from sqlalchemy import func

from app import db
from app.models import User, Patient, Doctor, Appointment, Invoice

bp = Blueprint("main", __name__)


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = db.session.scalar(
            db.select(User).where(User.username == username)
        )

        if user and user.check_password(password):
            login_user(user)
            flash("Welcome to MediFlow.", "success")
            return redirect(url_for("main.index"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("main.login"))


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@bp.get("/")
@login_required
def index():
    total_patients = db.session.scalar(
        db.select(func.count(Patient.id))
    ) or 0

    total_doctors = db.session.scalar(
        db.select(func.count(Doctor.id))
    ) or 0

    total_appointments = db.session.scalar(
        db.select(func.count(Appointment.id))
    ) or 0

    total_invoices = db.session.scalar(
        db.select(func.count(Invoice.id))
    ) or 0

    recent_patients = db.session.scalars(
        db.select(Patient)
        .order_by(Patient.id.desc())
        .limit(5)
    ).all()

    return render_template(
        "dashboard.html",
        total_patients=total_patients,
        total_doctors=total_doctors,
        total_appointments=total_appointments,
        total_invoices=total_invoices,
        recent_patients=recent_patients,
    )


# --------------------------------------------------
# DOCTORS
# --------------------------------------------------

@bp.get("/doctors")
@login_required
def doctors():
    doctor_list = db.session.scalars(
        db.select(Doctor).order_by(Doctor.name)
    ).all()

    return render_template("doctors.html", doctors=doctor_list)


# --------------------------------------------------
# PATIENT LIST AND REGISTRATION
# --------------------------------------------------

@bp.route("/patients", methods=["GET", "POST"])
@login_required
def patients():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()

        if not full_name or not phone:
            flash("Patient name and phone number are required.", "error")
            return redirect(url_for("main.patients"))

        patient = Patient(
            full_name=full_name,
            phone=phone,
            email=email or None,
        )

        db.session.add(patient)
        db.session.commit()

        flash("Patient registered successfully.", "success")
        return redirect(url_for("main.patients"))

    patient_list = db.session.scalars(
        db.select(Patient).order_by(Patient.id.desc())
    ).all()

    return render_template("patients.html", patients=patient_list)


# --------------------------------------------------
# EDIT PATIENT
# --------------------------------------------------

@bp.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
def edit_patient(patient_id):
    patient = db.get_or_404(Patient, patient_id)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()

        if not full_name or not phone:
            flash("Patient name and phone number are required.", "error")
            return redirect(
                url_for("main.edit_patient", patient_id=patient.id)
            )

        patient.full_name = full_name
        patient.phone = phone
        patient.email = email or None

        db.session.commit()
        flash("Patient details updated successfully.", "success")
        return redirect(url_for("main.patients"))

    return render_template("edit_patient.html", patient=patient)


# --------------------------------------------------
# DELETE PATIENT
# --------------------------------------------------

@bp.post("/patients/<int:patient_id>/delete")
@login_required
def delete_patient(patient_id):
    patient = db.get_or_404(Patient, patient_id)

    has_appointments = db.session.scalar(
        db.select(
            db.exists().where(Appointment.patient_id == patient.id)
        )
    )

    has_invoices = db.session.scalar(
        db.select(
            db.exists().where(Invoice.patient_id == patient.id)
        )
    )

    if has_appointments or has_invoices:
        flash(
            "This patient has appointments or invoices "
            "and cannot be deleted.",
            "error",
        )
        return redirect(url_for("main.patients"))

    db.session.delete(patient)
    db.session.commit()

    flash("Patient deleted successfully.", "success")
    return redirect(url_for("main.patients"))



from datetime import datetime


# --------------------------------------------------
# APPOINTMENTS
# --------------------------------------------------

@bp.route("/appointments", methods=["GET", "POST"])
@login_required
def appointments():
    if request.method == "POST":
        patient_id = request.form.get("patient_id", type=int)
        doctor_id = request.form.get("doctor_id", type=int)
        scheduled_value = request.form.get("scheduled_at", "").strip()

        if not patient_id or not doctor_id or not scheduled_value:
            flash("Please complete all appointment fields.", "error")
            return redirect(url_for("main.appointments"))

        patient = db.session.get(Patient, patient_id)
        doctor = db.session.get(Doctor, doctor_id)

        if not patient or not doctor:
            flash("Please select a valid patient and doctor.", "error")
            return redirect(url_for("main.appointments"))

        try:
            scheduled_at = datetime.fromisoformat(scheduled_value)
        except ValueError:
            flash("Please enter a valid appointment date and time.", "error")
            return redirect(url_for("main.appointments"))

        appointment = Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            scheduled_at=scheduled_at,
            status="Scheduled",
        )

        db.session.add(appointment)
        db.session.commit()

        flash("Appointment scheduled successfully.", "success")
        return redirect(url_for("main.appointments"))

    appointment_list = db.session.scalars(
        db.select(Appointment)
        .order_by(Appointment.scheduled_at.desc())
    ).all()

    patient_list = db.session.scalars(
        db.select(Patient).order_by(Patient.full_name)
    ).all()

    doctor_list = db.session.scalars(
        db.select(Doctor).order_by(Doctor.name)
    ).all()

    return render_template(
        "appointments.html",
        appointments=appointment_list,
        patients=patient_list,
        doctors=doctor_list,
    )


@bp.post("/appointments/<int:appointment_id>/status")
@login_required
def update_appointment_status(appointment_id):
    appointment = db.get_or_404(Appointment, appointment_id)

    allowed_statuses = {
        "Scheduled",
        "Completed",
        "Cancelled",
    }

    new_status = request.form.get("status", "").strip()

    if new_status not in allowed_statuses:
        flash("Invalid appointment status.", "error")
        return redirect(url_for("main.appointments"))

    appointment.status = new_status
    db.session.commit()

    flash("Appointment status updated successfully.", "success")
    return redirect(url_for("main.appointments"))
