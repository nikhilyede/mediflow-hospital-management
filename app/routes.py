from datetime import date, datetime
from functools import wraps
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, or_

from app import db
from app.models import Appointment, Doctor, Invoice, Patient, Payment, Service, User

bp = Blueprint("main", __name__)
PAYMENT_METHODS = ("Cash", "UPI", "Card", "Insurance", "Bank Transfer")
APPOINTMENT_STATUSES = ("Scheduled", "Completed", "Cancelled")


def roles_required(*allowed_roles):
    """Enforce role permissions on the server, including direct POST requests."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role not in allowed_roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


CLINICAL_ROLES = ("admin", "receptionist", "doctor")
MANAGEMENT_ROLES = ("admin", "receptionist")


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
        if user and user.is_active and user.check_password(password):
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
    role = current_user.role
    clinical_access = role in CLINICAL_ROLES
    billing_access = role in ("admin", "billing")
    totals = {
        "total_patients": db.session.scalar(db.select(func.count(Patient.id)).where(Patient.is_active.is_(True))) or 0,
        "total_doctors": (db.session.scalar(db.select(func.count(Doctor.id)).where(Doctor.is_active.is_(True))) or 0) if clinical_access else 0,
        "total_appointments": (db.session.scalar(db.select(func.count(Appointment.id))) or 0) if clinical_access else 0,
        "total_invoices": (db.session.scalar(db.select(func.count(Invoice.id))) or 0) if billing_access else 0,
    }
    recent_patients = db.session.scalars(
        db.select(Patient).where(Patient.is_active.is_(True)).order_by(Patient.id.desc()).limit(5)
    ).all()
    dashboard_doctors = db.session.scalars(
        db.select(Doctor).where(Doctor.is_active.is_(True)).order_by(Doctor.name).limit(8)
    ).all() if clinical_access else []
    upcoming_appointments = db.session.scalars(
        db.select(Appointment)
        .where(Appointment.scheduled_at >= now, Appointment.status == "Scheduled")
        .order_by(Appointment.scheduled_at.asc()).limit(6)
    ).all() if clinical_access else []
    invoices = db.session.scalars(db.select(Invoice)).all() if billing_access else []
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
@roles_required(*CLINICAL_ROLES)
def doctors():
    if request.method == "POST":
        if current_user.role not in MANAGEMENT_ROLES:
            abort(403)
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
    permanently_deletable_doctor_ids = {
        doctor.id for doctor in former_doctors
        if not db.session.scalar(db.select(db.exists().where(
            Appointment.doctor_id == doctor.id
        )))
    }
    return render_template(
        "doctors.html",
        doctors=active_doctors,
        former_doctors=former_doctors,
        permanently_deletable_doctor_ids=permanently_deletable_doctor_ids,
    )


@bp.post("/doctors/<int:doctor_id>/delete")
@login_required
@roles_required(*MANAGEMENT_ROLES)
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
@roles_required(*MANAGEMENT_ROLES)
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


@bp.post("/doctors/<int:doctor_id>/permanent-delete")
@login_required
@roles_required("admin")
def permanently_delete_doctor(doctor_id):
    """Permanently delete an inactive doctor only when no appointments reference them."""
    doctor = db.get_or_404(Doctor, doctor_id)
    if doctor.is_active:
        flash("Remove the doctor from active staff before permanently deleting the record.", "error")
        return redirect(url_for("main.doctors"))

    has_appointments = db.session.scalar(db.select(db.exists().where(
        Appointment.doctor_id == doctor.id
    )))
    if has_appointments:
        flash(
            "This doctor has appointment history. The inactive record must be retained to preserve clinical records.",
            "error",
        )
        return redirect(url_for("main.doctors"))

    name = doctor.name
    db.session.delete(doctor)
    db.session.commit()
    flash(f"{name} was permanently deleted.", "success")
    return redirect(url_for("main.doctors"))


@bp.route("/patients", methods=["GET", "POST"])
@login_required
def patients():
    if request.method == "POST":
        if current_user.role not in MANAGEMENT_ROLES:
            abort(403)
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
    permanently_deletable_patient_ids = {
        patient.id for patient in archived_patients
        if not db.session.scalar(db.select(db.exists().where(
            Appointment.patient_id == patient.id
        )))
        and not db.session.scalar(db.select(db.exists().where(
            Invoice.patient_id == patient.id
        )))
    }
    return render_template(
        "patients.html",
        patients=patient_list,
        archived_patients=archived_patients,
        permanently_deletable_patient_ids=permanently_deletable_patient_ids,
        search=search,
    )


@bp.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
@roles_required(*MANAGEMENT_ROLES)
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
@roles_required(*MANAGEMENT_ROLES)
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
@roles_required(*MANAGEMENT_ROLES)
def restore_patient(patient_id):
    patient = db.get_or_404(Patient, patient_id)
    patient.is_active = True
    db.session.commit()
    flash(f"{patient.full_name} was restored to the active patient directory.", "success")
    return redirect(url_for("main.patients"))


@bp.post("/patients/<int:patient_id>/permanent-delete")
@login_required
@roles_required("admin")
def permanently_delete_patient(patient_id):
    """Permanently delete an archived patient only when no clinical or billing records reference them."""
    patient = db.get_or_404(Patient, patient_id)
    if patient.is_active:
        flash("Archive the patient before permanently deleting the record.", "error")
        return redirect(url_for("main.patients"))

    has_appointments = db.session.scalar(db.select(db.exists().where(
        Appointment.patient_id == patient.id
    )))
    has_invoices = db.session.scalar(db.select(db.exists().where(
        Invoice.patient_id == patient.id
    )))
    if has_appointments or has_invoices:
        reasons = []
        if has_appointments:
            reasons.append("appointment history")
        if has_invoices:
            reasons.append("billing records")
        flash(
            f"This patient has {' and '.join(reasons)}. The archived record must be retained.",
            "error",
        )
        return redirect(url_for("main.patients"))

    name = patient.full_name
    db.session.delete(patient)
    db.session.commit()
    flash(f"{name} was permanently deleted.", "success")
    return redirect(url_for("main.patients"))


@bp.route("/appointments", methods=["GET", "POST"])
@login_required
@roles_required(*CLINICAL_ROLES)
def appointments():
    if request.method == "POST":
        if current_user.role not in MANAGEMENT_ROLES:
            abort(403)
        patient_id = request.form.get("patient_id", type=int)
        doctor_id = request.form.get("doctor_id", type=int)
        scheduled_value = request.form.get("scheduled_at", "").strip()

        # Validate required identifiers before querying the database.
        if not patient_id or not doctor_id or not scheduled_value:
            flash("Select a valid patient, doctor, and appointment time.", "error")
            return redirect(url_for("main.appointments"))

        patient = db.session.get(Patient, patient_id)
        doctor = db.session.get(Doctor, doctor_id)

        if not patient or not patient.is_active or not doctor or not doctor.is_active:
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
@roles_required(*CLINICAL_ROLES)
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


@bp.route("/billing/services", methods=["GET", "POST"])
@login_required
@roles_required("admin")
def manage_services():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip() or "General"
        gst_raw = request.form.get("gst_rate", "0").strip()
        try:
            price_paise = rupees_to_paise(request.form.get("price", ""))
            gst_rate = Decimal(gst_raw)
            if not gst_rate.is_finite() or gst_rate < 0 or gst_rate > 28:
                raise ValueError
        except (ValueError, InvalidOperation):
            flash("Enter a valid price and GST rate (0–28%).", "error")
            return redirect(url_for("main.manage_services"))
        if not name or len(name) > 120 or len(category) > 60:
            flash("Provide a service name (up to 120 characters) and category (up to 60).", "error")
            return redirect(url_for("main.manage_services"))
        existing = db.session.scalar(db.select(Service).where(func.lower(Service.name) == name.lower()))
        if existing:
            flash("A service with that name already exists.", "error")
            return redirect(url_for("main.manage_services"))
        db.session.add(Service(name=name, category=category, price_paise=price_paise, gst_rate=gst_rate))
        db.session.commit()
        flash("Service added to the price catalogue.", "success")
        return redirect(url_for("main.manage_services"))
    services = db.session.scalars(db.select(Service).order_by(Service.category, Service.name)).all()
    return render_template("services.html", services=services)


@bp.post("/billing/services/<int:service_id>/edit")
@login_required
@roles_required("admin")
def edit_service(service_id):
    service = db.get_or_404(Service, service_id)
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip() or "General"
    try:
        price_paise = rupees_to_paise(request.form.get("price", ""))
        gst_rate = Decimal(request.form.get("gst_rate", "0").strip())
        if not gst_rate.is_finite() or gst_rate < 0 or gst_rate > 28:
            raise ValueError
    except (ValueError, InvalidOperation):
        flash("Enter a valid price and GST rate (0–28%).", "error")
        return redirect(url_for("main.manage_services"))
    duplicate = db.session.scalar(db.select(Service).where(
        func.lower(Service.name) == name.lower(), Service.id != service.id
    )) if name else None
    if not name or len(name) > 120 or len(category) > 60 or duplicate:
        flash("Service name/category is invalid or the name is already in use.", "error")
    else:
        service.name, service.category = name, category
        service.price_paise, service.gst_rate = price_paise, gst_rate
        db.session.commit()
        flash("Service price and details updated. Existing invoices are unchanged.", "success")
    return redirect(url_for("main.manage_services"))


@bp.post("/billing/services/<int:service_id>/toggle")
@login_required
@roles_required("admin")
def toggle_service(service_id):
    service = db.get_or_404(Service, service_id)
    service.is_active = not service.is_active
    db.session.commit()
    flash("Service activated." if service.is_active else "Service deactivated; existing invoices are unchanged.", "success")
    return redirect(url_for("main.manage_services"))


@bp.route("/billing", methods=["GET", "POST"])
@login_required
@roles_required("admin", "billing")
def billing():
    if request.method == "POST":
        patient = db.session.get(Patient, request.form.get("patient_id", type=int))
        description = request.form.get("description", "").strip()
        service_id = request.form.get("service_id", type=int)
        selected_service = db.session.get(Service, service_id) if service_id else None

        if service_id and (not selected_service or not selected_service.is_active):
            flash(
                "That catalogue service is unavailable. Choose an active service or enter a custom item.",
                "error",
            )
            return redirect(url_for("main.billing"))

        try:
            if selected_service:
                description = selected_service.name
                subtotal = selected_service.price_paise
                gst_rate = Decimal(selected_service.gst_rate)
            else:
                subtotal = rupees_to_paise(request.form.get("subtotal", ""))
                gst_rate = Decimal(request.form.get("gst_rate", "5").strip())

            if not gst_rate.is_finite() or gst_rate < 0 or gst_rate > 28:
                raise ValueError("GST rate must be between 0 and 28 percent.")
        except (ValueError, InvalidOperation):
            flash("Enter a valid invoice amount and GST rate (0–28%).", "error")
            return redirect(url_for("main.billing"))

        if not patient or not patient.is_active or not description or len(description) > 200:
            flash("Select an active patient and provide a valid description.", "error")
            return redirect(url_for("main.billing"))

        gst_paise = int(
            (Decimal(subtotal) * gst_rate / Decimal(100)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        invoice = Invoice(
            patient_id=patient.id,
            description=description,
            subtotal_paise=subtotal,
            gst_paise=gst_paise,
            total_paise=subtotal + gst_paise,
        )
        db.session.add(invoice)
        db.session.commit()
        flash(f"Invoice #{invoice.id} created successfully.", "success")
        return redirect(url_for("main.billing", tab="outstanding"))

    search = request.args.get("q", "").strip()[:120]
    active_tab = request.args.get("tab", "outstanding").strip().lower()
    if active_tab not in {"outstanding", "history"}:
        active_tab = "outstanding"

    # Retain support for legacy status/date query parameters. The new UI
    # intentionally exposes only the compact search field and two tabs.
    status_filter = request.args.get("status", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    paid_total = (
        db.select(func.coalesce(func.sum(Payment.amount_paise), 0))
        .where(Payment.invoice_id == Invoice.id)
        .scalar_subquery()
    )

    invoice_search_conditions = []
    if search:
        invoice_search_conditions.extend([
            Patient.full_name.ilike(f"%{search}%"),
            Invoice.description.ilike(f"%{search}%"),
        ])
        invoice_number = search.upper().replace("INV-", "").lstrip("#")
        if invoice_number.isdigit():
            invoice_search_conditions.append(Invoice.id == int(invoice_number))

    invoice_query = db.select(Invoice).join(Patient).order_by(Invoice.id.desc())
    if invoice_search_conditions:
        invoice_query = invoice_query.where(or_(*invoice_search_conditions))

    if status_filter == "Paid":
        invoice_query = invoice_query.where(paid_total >= Invoice.total_paise)
    elif status_filter == "Partially Paid":
        invoice_query = invoice_query.where(
            paid_total > 0, paid_total < Invoice.total_paise
        )
    elif status_filter == "Unpaid":
        invoice_query = invoice_query.where(paid_total == 0)
    else:
        status_filter = ""

    try:
        if date_from:
            date.fromisoformat(date_from)
            invoice_query = invoice_query.where(
                func.date(Invoice.created_at) >= date_from
            )
        if date_to:
            date.fromisoformat(date_to)
            invoice_query = invoice_query.where(
                func.date(Invoice.created_at) <= date_to
            )
    except ValueError:
        flash("Enter valid invoice dates.", "error")
        return redirect(url_for("main.billing", tab=active_tab, q=search))

    # Keep the complete filtered invoice list for compatibility with
    # existing callers and tests.
    invoice_list = db.session.scalars(invoice_query).all()

    # Outstanding tab: only invoices with a remaining balance.
    outstanding_query = (
        db.select(Invoice)
        .join(Patient)
        .where(Invoice.total_paise > paid_total)
        .order_by(Invoice.id.desc())
    )
    if invoice_search_conditions:
        outstanding_query = outstanding_query.where(or_(*invoice_search_conditions))
    # Backward compatibility: when legacy status/date parameters are
    # explicitly supplied, display their filtered invoice results.
    # Normal Billing visits continue to show outstanding invoices only.
    legacy_filters_requested = bool(status_filter or date_from or date_to)

    if legacy_filters_requested:
        outstanding_invoices = invoice_list
    else:
        outstanding_invoices = db.session.scalars(outstanding_query).all()

    # Payment History tab: one row per recorded transaction.
    payment_query = (
        db.select(Payment)
        .join(Invoice, Payment.invoice_id == Invoice.id)
        .join(Patient, Invoice.patient_id == Patient.id)
        .order_by(Payment.created_at.desc(), Payment.id.desc())
    )
    if search:
        payment_conditions = [
            Patient.full_name.ilike(f"%{search}%"),
            Invoice.description.ilike(f"%{search}%"),
            Payment.method.ilike(f"%{search}%"),
        ]
        invoice_number = search.upper().replace("INV-", "").lstrip("#")
        if invoice_number.isdigit():
            payment_conditions.append(Invoice.id == int(invoice_number))
        payment_query = payment_query.where(or_(*payment_conditions))

    payment_history = db.session.scalars(payment_query).all()

    patient_list = db.session.scalars(
        db.select(Patient)
        .where(Patient.is_active.is_(True))
        .order_by(Patient.full_name)
    ).all()

    service_list = db.session.scalars(
        db.select(Service)
        .where(Service.is_active.is_(True))
        .order_by(Service.name)
    ).all()

    outstanding_total = sum(
        invoice.balance_paise for invoice in outstanding_invoices
    )

    return render_template(
        "billing.html",
        invoices=invoice_list,
        outstanding_invoices=outstanding_invoices,
        payments=payment_history,
        patients=patient_list,
        payment_methods=PAYMENT_METHODS,
        services=service_list,
        search=search,
        active_tab=active_tab,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
        total_invoices=len(invoice_list),
        outstanding_count=len(outstanding_invoices),
        outstanding_total=outstanding_total,
        payment_count=len(payment_history),
        filters_active=bool(search or status_filter or date_from or date_to),
    )


@bp.post("/billing/<int:invoice_id>/payments")
@login_required
@roles_required("admin", "billing")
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
    role = current_user.role
    result = {
        "patients": db.session.scalar(db.select(func.count(Patient.id)).where(Patient.is_active.is_(True))) or 0,
    }
    if role in CLINICAL_ROLES:
        result["doctors"] = db.session.scalar(db.select(func.count(Doctor.id)).where(Doctor.is_active.is_(True))) or 0
        result["appointments"] = db.session.scalar(db.select(func.count(Appointment.id))) or 0
    if role in ("admin", "billing"):
        invoices = db.session.scalars(db.select(Invoice)).all()
        result["invoices"] = len(invoices)
        result["outstanding_paise"] = sum(max(item.balance_paise, 0) for item in invoices)
    return jsonify(result)


# ---------------------------------------------------------------------------
# Staff account administration
# ---------------------------------------------------------------------------

@bp.route("/admin/users", methods=["GET", "POST"])
@login_required
@roles_required("admin")
def manage_users():
    if current_user.role != "admin":
        abort(403)

    allowed_roles = ("admin", "receptionist", "doctor", "billing")

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "receptionist").strip().lower()

        if not username or len(username) > 80:
            flash("Enter a username between 1 and 80 characters.", "error")
        elif db.session.scalar(
            db.select(User).where(func.lower(User.username) == username.lower())
        ):
            flash("That username already exists.", "error")
        elif len(password) < 12:
            flash("Password must contain at least 12 characters.", "error")
        elif role not in allowed_roles:
            flash("Select a valid staff role.", "error")
        else:
            user = User(username=username, role=role, is_active=True)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash(f"Account '{username}' created successfully.", "success")
            return redirect(url_for("main.manage_users"))

    users = db.session.scalars(
        db.select(User).order_by(User.username.asc())
    ).all()
    return render_template(
        "admin_users.html",
        users=users,
        allowed_roles=allowed_roles,
    )


@bp.route("/admin/change-password", methods=["GET", "POST"])
@login_required
@roles_required("admin")
def admin_change_password():
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not current_user.check_password(current_password):
            flash("Current password is incorrect.", "error")
        elif len(new_password) < 12:
            flash("New password must contain at least 12 characters.", "error")
        elif new_password != confirm_password:
            flash("New passwords do not match.", "error")
        elif current_password == new_password:
            flash("Choose a password different from your current password.", "error")
        else:
            current_user.set_password(new_password)
            current_user.session_version += 1
            db.session.commit()
            logout_user()
            flash("Password changed. Please log in again.", "success")
            return redirect(url_for("main.login"))

    return render_template("admin_change_password.html")


@bp.post("/admin/users/<int:user_id>/reset-password")
@login_required
@roles_required("admin")
def reset_user_password(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)

    if user.id == current_user.id:
        flash("Use the Change password page to update your own password.", "error")
        return redirect(url_for("main.manage_users"))

    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if len(new_password) < 12:
        flash("New password must contain at least 12 characters.", "error")
    elif new_password != confirm_password:
        flash("New passwords do not match.", "error")
    else:
        user.set_password(new_password)
        user.session_version += 1
        db.session.commit()
        flash(
            f"Password reset for '{user.username}'. Share the new password securely.",
            "success",
        )

    return redirect(url_for("main.manage_users"))


@bp.post("/admin/users/<int:user_id>/toggle")
@login_required
@roles_required("admin")
def toggle_user_active(user_id):
    if current_user.role != "admin":
        abort(403)

    user = db.session.get(User, user_id)
    if user is None:
        abort(404)

    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "error")
        return redirect(url_for("main.manage_users"))

    if user.is_active and user.role == "admin":
        active_admins = db.session.scalar(
            db.select(func.count(User.id)).where(
                User.role == "admin",
                User.is_active.is_(True),
            )
        ) or 0
        if active_admins <= 1:
            flash("The last active administrator cannot be deactivated.", "error")
            return redirect(url_for("main.manage_users"))

    user.is_active = not user.is_active
    user.session_version += 1
    db.session.commit()
    state = "activated" if user.is_active else "deactivated"
    flash(f"Account '{user.username}' {state}.", "success")
    return redirect(url_for("main.manage_users"))
