from decimal import Decimal

from app import db
from app.models import Invoice, Patient, Service, User


def login(client, username="testadmin", password="test-password-123"):
    response = client.post("/login", data={"username": username, "password": password})
    assert response.status_code == 302


def test_admin_can_create_edit_and_deactivate_catalogue_service(app, authenticated_client):
    response = authenticated_client.post("/billing/services", data={
        "name": "General Consultation", "category": "Consultation",
        "price": "500.00", "gst_rate": "5",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"General Consultation" in response.data
    with app.app_context():
        service = db.session.scalar(db.select(Service).where(Service.name == "General Consultation"))
        assert service.price_paise == 50000
        assert service.gst_rate == Decimal("5.00")
        service_id = service.id
    response = authenticated_client.post(f"/billing/services/{service_id}/edit", data={
        "name": "Specialist Consultation", "category": "Consultation",
        "price": "750.00", "gst_rate": "0",
    }, follow_redirects=True)
    assert b"Specialist Consultation" in response.data
    response = authenticated_client.post(f"/billing/services/{service_id}/toggle", follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        service = db.session.get(Service, service_id)
        assert service.is_active is False
        assert service.price_paise == 75000


def test_catalogue_rejects_invalid_price_and_duplicate_names(authenticated_client):
    bad = authenticated_client.post("/billing/services", data={
        "name": "Invalid", "price": "-1", "gst_rate": "5",
    }, follow_redirects=True)
    assert b"valid price" in bad.data
    authenticated_client.post("/billing/services", data={
        "name": "ECG", "category": "Diagnostics", "price": "300", "gst_rate": "0",
    })
    duplicate = authenticated_client.post("/billing/services", data={
        "name": "ecg", "category": "Diagnostics", "price": "350", "gst_rate": "0",
    }, follow_redirects=True)
    assert b"already exists" in duplicate.data


def test_catalogue_service_creates_invoice_using_server_price_and_tax(app, authenticated_client):
    with app.app_context():
        patient = Patient(full_name="Test Patient", phone="9999999999")
        service = Service(name="X-Ray", category="Diagnostics", price_paise=120000, gst_rate=Decimal("5"))
        db.session.add_all([patient, service])
        db.session.commit()
        patient_id, service_id = patient.id, service.id
    response = authenticated_client.post("/billing", data={
        "patient_id": patient_id, "service_id": service_id,
        "description": "tampered description", "subtotal": "1", "gst_rate": "0",
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        invoice = db.session.scalar(db.select(Invoice))
        assert invoice.description == "X-Ray"
        assert invoice.subtotal_paise == 120000
        assert invoice.gst_paise == 6000
        assert invoice.total_paise == 126000
        # Updating the catalogue never rewrites an issued invoice.
        service = db.session.get(Service, service_id)
        service.price_paise = 150000
        db.session.commit()
        db.session.refresh(invoice)
        assert invoice.subtotal_paise == 120000
        assert invoice.gst_paise == 6000
        assert invoice.total_paise == 126000

    # A new invoice must use the updated catalogue price and GST.
    response = authenticated_client.post("/billing", data={
        "patient_id": patient_id,
        "service_id": service_id,
        "description": "tampered description",
        "subtotal": "1",
        "gst_rate": "0",
    }, follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        invoices = db.session.scalars(
            db.select(Invoice).order_by(Invoice.id.asc())
        ).all()
        assert len(invoices) == 2
        assert invoices[0].subtotal_paise == 120000
        assert invoices[0].gst_paise == 6000
        assert invoices[0].total_paise == 126000
        assert invoices[1].description == "X-Ray"
        assert invoices[1].subtotal_paise == 150000
        assert invoices[1].gst_paise == 7500
        assert invoices[1].total_paise == 157500


def test_billing_user_cannot_manage_service_catalogue(app, client):
    with app.app_context():
        user = User(username="billing-catalogue", role="billing")
        user.set_password("long-test-password")
        db.session.add(user)
        db.session.commit()
    login(client, "billing-catalogue", "long-test-password")
    assert client.get("/billing/services").status_code == 403
    assert client.post("/billing/services", data={}).status_code == 403
