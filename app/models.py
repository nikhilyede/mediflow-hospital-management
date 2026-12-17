from datetime import datetime, timezone

from sqlalchemy import true

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app import db, login_manager


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="staff")
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=true())
    session_version = db.Column(db.Integer, nullable=False, default=1, server_default="1")

    def get_id(self):
        return f"{self.id}:{self.session_version}"

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    try:
        user_id, session_version = user_id.split(":", 1)
        user = db.session.scalar(
            db.select(User)
            .where(User.id == int(user_id))
            .execution_options(populate_existing=True)
        )
        if user is None or not user.is_active:
            return None
        if user.session_version != int(session_version):
            return None
        return user
    except (AttributeError, TypeError, ValueError):
        return None


class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=true())


class Doctor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    specialty = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=true())


class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient.id"), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor.id"), nullable=False)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Scheduled")
    patient = db.relationship("Patient")
    doctor = db.relationship("Doctor")


class Invoice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient.id"), nullable=False)
    description = db.Column(db.String(200), nullable=False)
    # Currency is stored as integer paise to avoid floating-point rounding errors.
    subtotal_paise = db.Column(db.Integer, nullable=False)
    gst_paise = db.Column(db.Integer, nullable=False)
    total_paise = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    patient = db.relationship("Patient")
    payments = db.relationship("Payment", back_populates="invoice", cascade="all, delete-orphan")

    @property
    def paid_paise(self):
        return sum(payment.amount_paise for payment in self.payments)

    @property
    def balance_paise(self):
        return self.total_paise - self.paid_paise

    @property
    def payment_status(self):
        if self.balance_paise <= 0:
            return "Paid"
        if self.paid_paise > 0:
            return "Partially Paid"
        return "Unpaid"


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoice.id"), nullable=False)
    amount_paise = db.Column(db.Integer, nullable=False)
    method = db.Column(db.String(30), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    invoice = db.relationship("Invoice", back_populates="payments")


class Service(db.Model):
    """Reusable hospital service price; invoice amounts remain independent snapshots."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    category = db.Column(db.String(60), nullable=False, default="General")
    price_paise = db.Column(db.Integer, nullable=False)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=true())
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
