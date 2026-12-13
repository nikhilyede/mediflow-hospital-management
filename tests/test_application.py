from datetime import datetime, timedelta

from sqlalchemy import func

from app import db
from app.models import Appointment, Doctor, Invoice, Patient, Payment


def seed_patient_doctor(app):
    with app.app_context():
        patient = Patient(full_name="Aarav Demo", phone="9000000000", email="aarav@example.test")
        doctor = Doctor(name="Dr. Test", specialty="General Medicine")
        db.session.add_all([patient, doctor])
        db.session.commit()
        return patient.id, doctor.id


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok", "database": "ok"}


def test_login_required_for_dashboard(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_dashboard_includes_upcoming_appointments(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        db.session.add(Appointment(patient_id=patient_id, doctor_id=doctor_id,
                                   scheduled_at=datetime.now() + timedelta(days=1)))
        db.session.commit()
    response = authenticated_client.get("/")
    assert response.status_code == 200
    assert b"Upcoming appointments" in response.data
    assert b"Aarav Demo" in response.data


def test_invoice_and_partial_payment_flow(app, authenticated_client):
    patient_id, _ = seed_patient_doctor(app)
    response = authenticated_client.post("/billing", data={
        "patient_id": patient_id, "description": "Consultation", "subtotal": "1000.00", "gst_rate": "5"
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        invoice = db.session.scalar(db.select(Invoice))
        assert invoice.total_paise == 105000
        invoice_id = invoice.id
    response = authenticated_client.post(f"/billing/{invoice_id}/payments", data={"amount": "400.00", "method": "UPI"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        invoice = db.session.get(Invoice, invoice_id)
        assert invoice.paid_paise == 40000
        assert invoice.balance_paise == 65000
        assert invoice.payment_status == "Partially Paid"
    authenticated_client.post(f"/billing/{invoice_id}/payments", data={"amount": "650.00", "method": "Cash"})
    with app.app_context():
        invoice = db.session.get(Invoice, invoice_id)
        assert invoice.payment_status == "Paid"
        assert invoice.balance_paise == 0
        assert db.session.scalar(db.select(func.count(Payment.id))) == 2


def test_payment_cannot_exceed_balance(app, authenticated_client):
    patient_id, _ = seed_patient_doctor(app)
    authenticated_client.post("/billing", data={"patient_id": patient_id, "description": "X-Ray", "subtotal": "100", "gst_rate": "0"})
    with app.app_context():
        invoice_id = db.session.scalar(db.select(Invoice.id))
    response = authenticated_client.post(f"/billing/{invoice_id}/payments", data={"amount": "101", "method": "Card"}, follow_redirects=True)
    assert b"Payment cannot exceed" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(func.count(Payment.id))) == 0


def test_metrics_endpoint_exposes_counts(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"mediflow_app_up 1" in response.data
    assert b"mediflow_patients_total" in response.data


def test_liveness_does_not_require_database(client):
    response = client.get("/live")
    assert response.status_code == 200
    assert response.json == {"status": "alive"}


def test_production_rejects_default_secret(tmp_path):
    import pytest
    from app import create_app

    with pytest.raises(RuntimeError, match="strong SECRET_KEY"):
        create_app({
            "APP_ENV": "production",
            "SECRET_KEY": "local-development-only-change-me",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'prod-test.db'}",
        })


def test_doctor_can_be_removed_without_appointments(app, authenticated_client):
    with app.app_context():
        doctor = Doctor(name="Dr. Removable", specialty="Dermatology")
        db.session.add(doctor)
        db.session.commit()
        doctor_id = doctor.id

    response = authenticated_client.post(
        f"/doctors/{doctor_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert b"permanently removed" in response.data
    with app.app_context():
        assert db.session.get(Doctor, doctor_id) is None


def test_doctor_with_appointment_cannot_be_removed(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        db.session.add(Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() + timedelta(days=1),
        ))
        db.session.commit()

    response = authenticated_client.post(
        f"/doctors/{doctor_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert b"still has scheduled appointments" in response.data
    with app.app_context():
        assert db.session.get(Doctor, doctor_id) is not None


def test_doctor_delete_requires_authentication(client, app):
    with app.app_context():
        doctor = Doctor(name="Dr. Protected", specialty="ENT")
        db.session.add(doctor)
        db.session.commit()
        doctor_id = doctor.id

    response = client.post(f"/doctors/{doctor_id}/delete")
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(Doctor, doctor_id) is not None


def test_dashboard_shows_doctor_management_actions(app, authenticated_client):
    with app.app_context():
        db.session.add(Doctor(name="Dr. Dashboard", specialty="Dermatology"))
        db.session.commit()
    response = authenticated_client.get("/")
    assert response.status_code == 200
    assert b"Clinical team" in response.data
    assert b"Dr. Dashboard" in response.data
    assert b"Remove" in response.data


def test_patient_can_be_deleted_after_only_cancelled_appointments(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        appointment = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() + timedelta(days=1),
            status="Scheduled",
        )
        db.session.add(appointment)
        db.session.commit()
        appointment_id = appointment.id

    cancel_response = authenticated_client.post(
        f"/appointments/{appointment_id}/status",
        data={"status": "Cancelled"}, follow_redirects=True,
    )
    assert cancel_response.status_code == 200
    response = authenticated_client.post(
        f"/patients/{patient_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert b"permanently deleted" in response.data
    with app.app_context():
        assert db.session.get(Patient, patient_id) is None
        assert db.session.get(Appointment, appointment_id) is None


def test_patient_with_scheduled_appointment_must_cancel_before_removal(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        db.session.add(Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() + timedelta(days=1),
            status="Scheduled",
        ))
        db.session.commit()

    response = authenticated_client.post(
        f"/patients/{patient_id}/delete", follow_redirects=True
    )
    assert b"Cancel or complete" in response.data
    with app.app_context():
        assert db.session.get(Patient, patient_id).is_active is True
        assert db.session.scalar(db.select(func.count(Appointment.id))) == 1


def test_patient_with_completed_visit_is_archived_and_history_preserved(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        appointment = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() - timedelta(days=1),
            status="Completed",
        )
        db.session.add(appointment)
        db.session.commit()
        appointment_id = appointment.id

    response = authenticated_client.post(
        f"/patients/{patient_id}/delete", follow_redirects=True
    )
    assert b"archived" in response.data
    with app.app_context():
        patient = db.session.get(Patient, patient_id)
        assert patient is not None and patient.is_active is False
        assert db.session.get(Appointment, appointment_id) is not None


def test_patient_with_invoice_is_archived_and_invoice_preserved(app, authenticated_client):
    patient_id, _ = seed_patient_doctor(app)
    with app.app_context():
        invoice = Invoice(
            patient_id=patient_id,
            description="Consultation",
            subtotal_paise=10000,
            gst_paise=500,
            total_paise=10500,
        )
        db.session.add(invoice)
        db.session.commit()
        invoice_id = invoice.id

    response = authenticated_client.post(
        f"/patients/{patient_id}/delete", follow_redirects=True
    )
    assert b"archived" in response.data
    with app.app_context():
        assert db.session.get(Patient, patient_id).is_active is False
        assert db.session.get(Invoice, invoice_id) is not None


def test_archived_patient_can_be_restored(app, authenticated_client):
    patient_id, _ = seed_patient_doctor(app)
    with app.app_context():
        patient = db.session.get(Patient, patient_id)
        patient.is_active = False
        db.session.commit()

    response = authenticated_client.post(
        f"/patients/{patient_id}/restore", follow_redirects=True
    )
    assert b"restored" in response.data
    with app.app_context():
        assert db.session.get(Patient, patient_id).is_active is True


def test_doctor_with_history_is_deactivated_not_deleted(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        db.session.add(Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() - timedelta(days=1),
            status="Cancelled",
        ))
        db.session.commit()

    response = authenticated_client.post(
        f"/doctors/{doctor_id}/delete", follow_redirects=True
    )
    assert b"removed from active staff" in response.data
    with app.app_context():
        doctor = db.session.get(Doctor, doctor_id)
        assert doctor is not None and doctor.is_active is False
        assert db.session.scalar(db.select(func.count(Appointment.id))) == 1

    appointments_page = authenticated_client.get("/appointments")
    # The former doctor remains visible in history but is absent from the new-booking select.
    assert f'<option value="{doctor_id}">'.encode() not in appointments_page.data
    assert b"Dr. Test" in appointments_page.data


def test_doctor_with_scheduled_appointment_cannot_be_deactivated_until_resolved(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        db.session.add(Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() + timedelta(days=1),
            status="Scheduled",
        ))
        db.session.commit()

    response = authenticated_client.post(
        f"/doctors/{doctor_id}/delete", follow_redirects=True
    )
    assert b"still has scheduled appointments" in response.data
    with app.app_context():
        assert db.session.get(Doctor, doctor_id).is_active is True


def test_inactive_doctor_cannot_be_assigned_to_new_appointment(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        doctor = db.session.get(Doctor, doctor_id)
        doctor.is_active = False
        db.session.commit()

    response = authenticated_client.post("/appointments", data={
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "scheduled_at": (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"),
    }, follow_redirects=True)
    assert b"Select a valid patient, doctor" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(func.count(Appointment.id))) == 0


def test_completed_appointment_status_is_final(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        appointment = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() - timedelta(days=1),
            status="Completed",
        )
        db.session.add(appointment)
        db.session.commit()
        appointment_id = appointment.id

    response = authenticated_client.post(
        f"/appointments/{appointment_id}/status",
        data={"status": "Cancelled"}, follow_redirects=True,
    )
    assert b"are final and cannot be changed" in response.data
    with app.app_context():
        assert db.session.get(Appointment, appointment_id).status == "Completed"


def test_inactive_doctor_can_be_reactivated(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        db.session.add(Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() - timedelta(days=1),
            status="Completed",
        ))
        doctor = db.session.get(Doctor, doctor_id)
        doctor.is_active = False
        db.session.commit()

    response = authenticated_client.post(
        f"/doctors/{doctor_id}/reactivate", follow_redirects=True
    )
    assert b"available for new appointments" in response.data
    with app.app_context():
        assert db.session.get(Doctor, doctor_id).is_active is True


def test_archived_patient_is_not_available_for_new_invoice(app, authenticated_client):
    patient_id, _ = seed_patient_doctor(app)
    with app.app_context():
        db.session.get(Patient, patient_id).is_active = False
        db.session.commit()

    response = authenticated_client.post("/billing", data={
        "patient_id": patient_id,
        "description": "Consultation",
        "subtotal": "100",
        "gst_rate": "0",
    }, follow_redirects=True)
    assert b"Select an active patient" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(func.count(Invoice.id))) == 0


def test_inactive_doctor_without_history_can_be_permanently_deleted(app, authenticated_client):
    with app.app_context():
        doctor = Doctor(name="Dr. No History", specialty="General Medicine", is_active=False)
        db.session.add(doctor)
        db.session.commit()
        doctor_id = doctor.id

    response = authenticated_client.post(
        f"/doctors/{doctor_id}/permanent-delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert b"permanently deleted" in response.data
    with app.app_context():
        assert db.session.get(Doctor, doctor_id) is None


def test_inactive_doctor_with_history_cannot_be_permanently_deleted(app, authenticated_client):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        doctor = db.session.get(Doctor, doctor_id)
        doctor.is_active = False
        db.session.add(Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() - timedelta(days=1),
            status="Completed",
        ))
        db.session.commit()

    response = authenticated_client.post(
        f"/doctors/{doctor_id}/permanent-delete", follow_redirects=True
    )
    assert b"appointment history" in response.data
    with app.app_context():
        assert db.session.get(Doctor, doctor_id) is not None
        assert db.session.scalar(db.select(func.count(Appointment.id))) == 1


def test_archived_patient_without_history_can_be_permanently_deleted(app, authenticated_client):
    with app.app_context():
        patient = Patient(
            full_name="Archived Clean Patient",
            phone="9000000001",
            is_active=False,
        )
        db.session.add(patient)
        db.session.commit()
        patient_id = patient.id

    response = authenticated_client.post(
        f"/patients/{patient_id}/permanent-delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert b"permanently deleted" in response.data
    with app.app_context():
        assert db.session.get(Patient, patient_id) is None


def test_archived_patient_with_clinical_or_billing_history_cannot_be_permanently_deleted(
    app, authenticated_client
):
    patient_id, doctor_id = seed_patient_doctor(app)
    with app.app_context():
        patient = db.session.get(Patient, patient_id)
        patient.is_active = False
        db.session.add(Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_at=datetime.now() - timedelta(days=1),
            status="Completed",
        ))
        db.session.commit()

    response = authenticated_client.post(
        f"/patients/{patient_id}/permanent-delete", follow_redirects=True
    )
    assert b"appointment history" in response.data
    with app.app_context():
        assert db.session.get(Patient, patient_id) is not None
        assert db.session.scalar(db.select(func.count(Appointment.id))) == 1


def test_dashboard_header_does_not_show_application_online_badge(authenticated_client):
    response = authenticated_client.get("/")
    assert response.status_code == 200
    assert b"Application Online" not in response.data
