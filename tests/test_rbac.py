from app import db
from app.models import Doctor, Patient, User


def login_as(client, username, password="long-test-password"):
    response = client.post("/login", data={"username": username, "password": password})
    assert response.status_code == 302


def add_user(app, username, role):
    with app.app_context():
        user = User(username=username, role=role)
        user.set_password("long-test-password")
        db.session.add(user)
        db.session.commit()


def test_receptionist_can_manage_clinical_pages_but_not_billing(app, client):
    add_user(app, "reception-rbac", "receptionist")
    login_as(client, "reception-rbac")
    assert client.get("/patients").status_code == 200
    assert client.get("/doctors").status_code == 200
    assert client.get("/appointments").status_code == 200
    assert client.get("/billing").status_code == 403
    assert client.post("/billing", data={}).status_code == 403


def test_doctor_can_view_clinical_pages_but_cannot_mutate_directories(app, client):
    add_user(app, "doctor-rbac", "doctor")
    login_as(client, "doctor-rbac")
    assert client.get("/patients").status_code == 200
    assert client.get("/doctors").status_code == 200
    assert client.get("/appointments").status_code == 200
    assert client.get("/billing").status_code == 403
    assert client.post("/patients", data={}).status_code == 403
    assert client.post("/doctors", data={}).status_code == 403


def test_billing_user_can_view_patients_and_billing_only(app, client):
    add_user(app, "billing-rbac", "billing")
    login_as(client, "billing-rbac")
    assert client.get("/patients").status_code == 200
    assert client.get("/billing").status_code == 200
    assert client.get("/doctors").status_code == 403
    assert client.get("/appointments").status_code == 403
    assert client.post("/patients", data={}).status_code == 403


def test_doctor_cannot_edit_or_archive_patient_by_direct_url(app, client):
    add_user(app, "doctor-direct", "doctor")
    login_as(client, "doctor-direct")
    assert client.get("/patients/1/edit").status_code == 403
    assert client.post("/patients/1/delete").status_code == 403
    assert client.post("/patients/1/restore").status_code == 403


def test_billing_user_cannot_manage_staff(app, client):
    add_user(app, "billing-staff", "billing")
    login_as(client, "billing-staff")
    assert client.get("/admin/users").status_code == 403
    assert client.post("/admin/users", data={}).status_code == 403


def test_api_summary_does_not_expose_financial_data_to_doctor(app, client):
    add_user(app, "doctor-api", "doctor")
    login_as(client, "doctor-api")
    response = client.get("/api/summary")
    assert response.status_code == 200
    data = response.get_json()
    assert "patients" in data
    assert "doctors" in data
    assert "appointments" in data
    assert "invoices" not in data
    assert "outstanding_paise" not in data


def test_api_summary_does_not_expose_clinical_data_to_billing(app, client):
    add_user(app, "billing-api", "billing")
    login_as(client, "billing-api")
    response = client.get("/api/summary")
    assert response.status_code == 200
    data = response.get_json()
    assert "patients" in data
    assert "invoices" in data
    assert "outstanding_paise" in data
    assert "doctors" not in data
    assert "appointments" not in data


def test_admin_dashboard_shows_clinical_and_financial_sections(app, client):
    login_as(client, "testadmin", "test-password-123")
    response = client.get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Upcoming appointments" in page
    assert "Active clinical team" in page
    assert "Payments received" in page
    assert "Outstanding balance" in page
    assert "Create invoice" in page


def test_receptionist_dashboard_hides_financial_sections(app, client):
    add_user(app, "reception-dashboard", "receptionist")
    login_as(client, "reception-dashboard")
    response = client.get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Upcoming appointments" in page
    assert "Active clinical team" in page
    assert "Register patient" in page
    assert "Payments received" not in page
    assert "Outstanding balance" not in page
    assert "Create invoice" not in page


def test_doctor_dashboard_is_read_only_and_hides_financial_sections(app, client):
    add_user(app, "doctor-dashboard", "doctor")
    login_as(client, "doctor-dashboard")
    response = client.get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Upcoming appointments" in page
    assert "Active clinical team" in page
    assert "Payments received" not in page
    assert "Outstanding balance" not in page
    assert "Create invoice" not in page
    assert "Register patient" not in page
    assert "Remove from active staff" not in page


def test_billing_dashboard_hides_clinical_management_sections(app, client):
    add_user(app, "billing-dashboard", "billing")
    login_as(client, "billing-dashboard")
    response = client.get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Payments received" in page
    assert "Outstanding balance" in page
    assert "Upcoming appointments" not in page
    assert "Active clinical team" not in page
    assert "Book appointment" not in page
    assert "DOCTORS" not in page



def test_receptionist_cannot_permanently_delete_archived_records(app, client):
    add_user(app, "reception-delete-rbac", "receptionist")

    with app.app_context():
        doctor = Doctor(name="Archived Doctor", specialty="General", is_active=False)
        patient = Patient(
            full_name="Archived Patient",
            phone="9000000000",
            email="archived@example.com",
            is_active=False,
        )
        db.session.add_all([doctor, patient])
        db.session.commit()
        doctor_id = doctor.id
        patient_id = patient.id

    login_as(client, "reception-delete-rbac")

    assert client.post(
        f"/doctors/{doctor_id}/permanent-delete"
    ).status_code == 403
    assert client.post(
        f"/patients/{patient_id}/permanent-delete"
    ).status_code == 403

    with app.app_context():
        assert db.session.get(Doctor, doctor_id) is not None
        assert db.session.get(Patient, patient_id) is not None
