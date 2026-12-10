from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, or_

from app import db
from app.models import Appointment, Doctor, Invoice, Patient, Payment, User

bp = Blueprint("main", __name__)
PAYMENT_METHODS = ("Cash", "UPI", "Card", "Insurance", "Bank Transfer")
APPOINTMENT_STATUSES = ("Scheduled", "Completed", "Cancelled")


def rupees_to_paise(value):
    """Convert a user-entered rupee amount to integer paise safely."""
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        raise ValueError("Enter a valid amount.")
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    if amount.as_tuple().exponent < -2:
        raise ValueError("Use no more than two decimal places.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = db.session.scalar(db.select(User).where(User.username == username))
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


@bp.get("/")
@login_required
def index():
    now = datetime.now()
    totals = {
        "total_patients": db.session.scalar(db.select(func.count(Patient.id)).where(Patient.is_active.is_(True))) or 0,
        "total_doctors": db.session.scalar(db.select(func.count(Doctor.id)).where(Doctor.is_active.is_(True))) or 0,
        "total_appointments": db.session.scalar(db.select(func.count(Appointment.id))) or 0,
        "total_invoices": db.session.scalar(db.select(func.count(Invoice.id))) or 0,
    }
    recent_patients = db.session.scalars(
        db.select(Patient).where(Patient.is_active.is_(True)).order_by(Patient.id.desc()).limit(5)
    ).all()
    dashboard_doctors = db.session.scalars(
        db.select(Doctor).where(Doctor.is_active.is_(True)).order_by(Doctor.name).limit(8)
    ).all()
    upcoming_appointments = db.session.scalars(
        db.select(Appointment)
        .where(Appointment.scheduled_at >= now, Appointment.status == "Scheduled")
        .order_by(Appointment.scheduled_at.asc()).limit(6)
    ).all()
    invoices = db.session.scalars(db.select(Invoice)).all()
    outstanding_paise = sum(max(invoice.balance_paise, 0) for invoice in invoices)
    paid_paise = sum(invoice.paid_paise for invoice in invoices)
    return render_template(
        "dashboard.html", **totals, recent_patients=recent_patients,
        dashboard_doctors=dashboard_doctors,
        upcoming_appointments=upcoming_appointments,
        outstanding_paise=outstanding_paise, paid_paise=paid_paise,
    )


@bp.route("/doctors", methods=["GET", "POST"])
@login_required
def doctors():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        specialty = request.form.get("specialty", "").strip()
        if not name or not specialty:
            flash("Doctor name and specialty are required.", "error")
        elif len(name) > 120 or len(specialty) > 100:
            flash("Doctor name or specialty is too long.", "error")
        elif db.session.scalar(db.select(Doctor.id).where(
            func.lower(Doctor.name) == name.lower(), Doctor.is_active.is_(True)
        )):
            flash("An active doctor with this name is already registered.", "error")
        else:
            db.session.add(Doctor(name=name, specialty=specialty, is_active=True))
            db.session.commit()
            flash("Doctor added successfully.", "success")
        return redirect(url_for("main.doctors"))
    active_doctors = db.session.scalars(
        db.select(Doctor).where(Doctor.is_active.is_(True)).order_by(Doctor.name)
    ).all()
    former_doctors = db.session.scalars(
        db.select(Doctor).where(Doctor.is_active.is_(False)).order_by(Doctor.name)
    ).all()
    return render_template("doctors.html", doctors=active_doctors, former_doctors=former_doctors)


@bp.post("/doctors/<int:doctor_id>/delete")
@login_required
def delete_doctor(doctor_id):
    """Remove a doctor from active staff; retain linked history safely."""
    doctor = db.get_or_404(Doctor, doctor_id)
    if not doctor.is_active:
        flash("This doctor is already inactive.", "info")
        return redirect(url_for("main.index") if request.form.get("return_to") == "dashboard" else url_for("main.doctors"))

    has_appointments = db.session.scalar(
        db.select(db.exists().where(Appointment.doctor_id == doctor.id))
    )
    has_scheduled = db.session.scalar(db.select(db.exists().where(
        Appointment.doctor_id == doctor.id, Appointment.status == "Scheduled"
    )))
    if has_scheduled:
        flash(
            "This doctor still has scheduled appointments. Cancel or reassign those visits before removing the doctor from active staff.",
            "error",
        )
    elif has_appointments:
        doctor.is_active = False
        db.session.commit()
        flash(
            f"{doctor.name} was removed from active staff. Historical appointments were preserved.",
            "success",
        )
    else:
        db.session.delete(doctor)
        db.session.commit()
        flash(f"{doctor.name} was permanently removed; no appointment history was linked.", "success")
    return redirect(url_for("main.index") if request.form.get("return_to") == "dashboard" else url_for("main.doctors"))


@bp.post("/doctors/<int:doctor_id>/reactivate")
@login_required
def reactivate_doctor(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)
    duplicate = db.session.scalar(db.select(Doctor.id).where(
        Doctor.id != doctor.id,
        func.lower(Doctor.name) == doctor.name.lower(),
        Doctor.is_active.is_(True),
    ))
    if duplicate:
        flash("Another active doctor already uses this name. Update that record before reactivating.", "error")
        return redirect(url_for("main.doctors"))
    doctor.is_active = True
    db.session.commit()
    flash(f"{doctor.name} is active and available for new appointments.", "success")
    return redirect(url_for("main.doctors"))


@bp.route("/patients", methods=["GET", "POST"])
@login_required
def patients():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        if not full_name or not phone:
            flash("Patient name and phone number are required.", "error")
        elif len(full_name) > 120 or len(phone) > 30 or len(email) > 120:
            flash("One or more patient fields are too long.", "error")
        else:
            db.session.add(Patient(full_name=full_name, phone=phone, email=email or None))
            db.session.commit()
            flash("Patient registered successfully.", "success")
        return redirect(url_for("main.patients"))
    search = request.args.get("q", "").strip()
    query = db.select(Patient).where(Patient.is_active.is_(True))
    if search:
        term = f"%{search}%"
        query = query.where(or_(Patient.full_name.ilike(term), Patient.phone.ilike(term), Patient.email.ilike(term)))
    patient_list = db.session.scalars(query.order_by(Patient.id.desc())).all()
    archived_patients = db.session.scalars(
        db.select(Patient).where(Patient.is_active.is_(False)).order_by(Patient.id.desc())
    ).all()
    return render_template(
        "patients.html", patients=patient_list, archived_patients=archived_patients, search=search
    )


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
        elif len(full_name) > 120 or len(phone) > 30 or len(email) > 120:
            flash("One or more patient fields are too long.", "error")
        else:
            patient.full_name, patient.phone, patient.email = full_name, phone, email or None
            db.session.commit()
            flash("Patient details updated successfully.", "success")
            return redirect(url_for("main.patients"))
    return render_template("edit_patient.html", patient=patient)


@bp.post("/patients/<int:patient_id>/delete")
@login_required
def delete_patient(patient_id):
    """Delete clean records; archive patients whose clinical/billing history must remain."""
    patient = db.get_or_404(Patient, patient_id)
    if not patient.is_active:
        flash("This patient is already archived.", "info")
        return redirect(url_for("main.patients"))

    has_scheduled = db.session.scalar(db.select(db.exists().where(
        Appointment.patient_id == patient.id, Appointment.status == "Scheduled"
    )))
    if has_scheduled:
        flash("Cancel or complete this patient's scheduled appointments before removing the record.", "error")
        return redirect(url_for("main.patients"))

    has_clinical_history = db.session.scalar(db.select(db.exists().where(
        Appointment.patient_id == patient.id, Appointment.status != "Cancelled"
    )))
    has_invoices = db.session.scalar(db.select(db.exists().where(Invoice.patient_id == patient.id)))

    # Cancelled appointments are operational records, not clinical history. Remove
    # those rows before deleting the patient so stale foreign keys cannot block it.
    db.session.execute(
        db.delete(Appointment).where(
            Appointment.patient_id == patient.id, Appointment.status == "Cancelled"
        )
    )

    if has_clinical_history or has_invoices:
        patient.is_active = False
        db.session.commit()
        reasons = []
        if has_clinical_history:
            reasons.append("clinical appointment history")
        if has_invoices:
            reasons.append("billing records")
        flash(
            f"{patient.full_name} was archived because the record contains {' and '.join(reasons)}. "
            "Historical information was preserved and the patient is no longer available for new bookings.",
            "success",
        )
    else:
        db.session.delete(patient)
        db.session.commit()
        flash("Patient and cancelled appointment records were permanently deleted.", "success")
    return redirect(url_for("main.patients"))


@bp.post("/patients/<int:patient_id>/restore")
@login_required
def restore_patient(patient_id):
    patient = db.get_or_404(Patient, patient_id)
    patient.is_active = True
    db.session.commit()
    flash(f"{patient.full_name} was restored to the active patient directory.", "success")
    return redirect(url_for("main.patients"))


@bp.route("/appointments", methods=["GET", "POST"])
@login_required
def appointments():
    if request.method == "POST":
        patient_id = request.form.get("patient_id", type=int)
        doctor_id = request.form.get("doctor_id", type=int)
        scheduled_value = request.form.get("scheduled_at", "").strip()
        patient, doctor = db.session.get(Patient, patient_id), db.session.get(Doctor, doctor_id)
        if not patient or not patient.is_active or not doctor or not doctor.is_active or not scheduled_value:
            flash("Select a valid patient, doctor, and appointment time.", "error")
            return redirect(url_for("main.appointments"))
        try:
            scheduled_at = datetime.fromisoformat(scheduled_value)
            if scheduled_at.tzinfo is not None:
                raise ValueError("Timezone offsets are not accepted for local appointment times.")
        except ValueError:
            flash("Please enter a valid local appointment date and time.", "error")
            return redirect(url_for("main.appointments"))
        if scheduled_at <= datetime.now():
            flash("Appointment must be scheduled in the future.", "error")
            return redirect(url_for("main.appointments"))
        conflict = db.session.scalar(db.select(Appointment.id).where(
            Appointment.doctor_id == doctor.id,
            Appointment.scheduled_at == scheduled_at,
            Appointment.status == "Scheduled",
        ))
        if conflict:
            flash("This doctor already has an appointment at that time.", "error")
            return redirect(url_for("main.appointments"))
        patient_conflict = db.session.scalar(db.select(Appointment.id).where(
            Appointment.patient_id == patient.id,
            Appointment.scheduled_at == scheduled_at,
            Appointment.status == "Scheduled",
        ))
        if patient_conflict:
            flash("This patient already has an appointment at that time.", "error")
            return redirect(url_for("main.appointments"))
        db.session.add(Appointment(patient_id=patient.id, doctor_id=doctor.id, scheduled_at=scheduled_at))
        db.session.commit()
        flash("Appointment scheduled successfully.", "success")
        return redirect(url_for("main.appointments"))
    appointment_list = db.session.scalars(db.select(Appointment).order_by(Appointment.scheduled_at.desc())).all()
    patient_list = db.session.scalars(db.select(Patient).where(Patient.is_active.is_(True)).order_by(Patient.full_name)).all()
    doctor_list = db.session.scalars(db.select(Doctor).where(Doctor.is_active.is_(True)).order_by(Doctor.name)).all()
    return render_template("appointments.html", appointments=appointment_list, patients=patient_list, doctors=doctor_list)


@bp.post("/appointments/<int:appointment_id>/status")
@login_required
def update_appointment_status(appointment_id):
    appointment = db.get_or_404(Appointment, appointment_id)
    new_status = request.form.get("status", "").strip()
    if new_status not in APPOINTMENT_STATUSES:
        flash("Invalid appointment status.", "error")
    elif appointment.status != "Scheduled":
        flash("Completed and cancelled appointments are final and cannot be changed.", "error")
    else:
        appointment.status = new_status
        db.session.commit()
        flash("Appointment status updated.", "success")
    return redirect(url_for("main.appointments"))


@bp.route("/billing", methods=["GET", "POST"])
@login_required
def billing():
    if request.method == "POST":
        patient = db.session.get(Patient, request.form.get("patient_id", type=int))
        description = request.form.get("description", "").strip()
        gst_raw = request.form.get("gst_rate", "5").strip()
        try:
            subtotal = rupees_to_paise(request.form.get("subtotal", ""))
            gst_rate = Decimal(gst_raw)
            if not gst_rate.is_finite() or gst_rate < 0 or gst_rate > 28:
                raise ValueError("GST rate must be between 0 and 28 percent.")
        except (ValueError, InvalidOperation):
            flash("Enter a valid invoice amount and GST rate (0–28%).", "error")
            return redirect(url_for("main.billing"))
        if not patient or not patient.is_active or not description or len(description) > 200:
            flash("Select an active patient and provide a valid description.", "error")
            return redirect(url_for("main.billing"))
        gst_paise = int((Decimal(subtotal) * gst_rate / Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        invoice = Invoice(patient_id=patient.id, description=description, subtotal_paise=subtotal,
                          gst_paise=gst_paise, total_paise=subtotal + gst_paise)
        db.session.add(invoice)
        db.session.commit()
        flash(f"Invoice #{invoice.id} created successfully.", "success")
        return redirect(url_for("main.billing"))
    invoice_list = db.session.scalars(db.select(Invoice).order_by(Invoice.id.desc())).all()
    patient_list = db.session.scalars(db.select(Patient).where(Patient.is_active.is_(True)).order_by(Patient.full_name)).all()
    return render_template("billing.html", invoices=invoice_list, patients=patient_list, payment_methods=PAYMENT_METHODS)


@bp.post("/billing/<int:invoice_id>/payments")
@login_required
def record_payment(invoice_id):
    invoice = db.get_or_404(Invoice, invoice_id)
    method = request.form.get("method", "").strip()
    try:
        amount_paise = rupees_to_paise(request.form.get("amount", ""))
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("main.billing"))
    if method not in PAYMENT_METHODS:
        flash("Select a valid payment method.", "error")
    elif invoice.balance_paise <= 0:
        flash("This invoice is already fully paid.", "error")
    elif amount_paise > invoice.balance_paise:
        flash("Payment cannot exceed the outstanding balance.", "error")
    else:
        db.session.add(Payment(invoice_id=invoice.id, amount_paise=amount_paise, method=method))
        db.session.commit()
        flash("Payment recorded successfully.", "success")
    return redirect(url_for("main.billing"))


@bp.get("/api/summary")
@login_required
def api_summary():
    invoices = db.session.scalars(db.select(Invoice)).all()
    return jsonify({
        "patients": db.session.scalar(db.select(func.count(Patient.id)).where(Patient.is_active.is_(True))) or 0,
        "doctors": db.session.scalar(db.select(func.count(Doctor.id)).where(Doctor.is_active.is_(True))) or 0,
        "appointments": db.session.scalar(db.select(func.count(Appointment.id))) or 0,
        "invoices": len(invoices),
        "outstanding_paise": sum(max(item.balance_paise, 0) for item in invoices),
    })
