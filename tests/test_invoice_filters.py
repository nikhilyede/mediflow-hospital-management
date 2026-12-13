from app import db
from app.models import Invoice, Patient, Payment


def test_invoice_register_searches_patient_description_and_invoice_id(
    app, authenticated_client
):
    with app.app_context():
        patient = Patient(full_name="Aarav Sharma", phone="9000000001")
        db.session.add(patient)
        db.session.flush()

        db.session.add_all([
            Invoice(
                patient_id=patient.id,
                description="MRI Scan",
                subtotal_paise=100000,
                gst_paise=5000,
                total_paise=105000,
            ),
            Invoice(
                patient_id=patient.id,
                description="Blood Test",
                subtotal_paise=20000,
                gst_paise=1000,
                total_paise=21000,
            ),
        ])
        db.session.commit()

    assert b"MRI Scan" in authenticated_client.get(
        "/billing?q=MRI"
    ).data
    assert b"Blood Test" not in authenticated_client.get(
        "/billing?q=MRI"
    ).data
    assert b"Aarav Sharma" in authenticated_client.get(
        "/billing?q=Aarav"
    ).data
    assert b"INV-0001" in authenticated_client.get(
        "/billing?q=INV-0001"
    ).data


def test_invoice_register_filters_payment_status(app, authenticated_client):
    with app.app_context():
        patient = Patient(full_name="Status Test", phone="9000000002")
        db.session.add(patient)
        db.session.flush()

        unpaid = Invoice(
            patient_id=patient.id,
            description="Unpaid Service",
            subtotal_paise=10000,
            gst_paise=0,
            total_paise=10000,
        )
        partial = Invoice(
            patient_id=patient.id,
            description="Partial Service",
            subtotal_paise=20000,
            gst_paise=0,
            total_paise=20000,
        )
        paid = Invoice(
            patient_id=patient.id,
            description="Paid Service",
            subtotal_paise=30000,
            gst_paise=0,
            total_paise=30000,
        )
        db.session.add_all([unpaid, partial, paid])
        db.session.flush()

        db.session.add_all([
            Payment(invoice_id=partial.id, amount_paise=5000, method="UPI"),
            Payment(invoice_id=paid.id, amount_paise=30000, method="Cash"),
        ])
        db.session.commit()

    paid_page = authenticated_client.get("/billing?status=Paid")
    partial_page = authenticated_client.get("/billing?status=Partially+Paid")
    unpaid_page = authenticated_client.get("/billing?status=Unpaid")

    assert b"Paid Service" in paid_page.data
    assert b"Unpaid Service" not in paid_page.data
    assert b"Partial Service" in partial_page.data
    assert b"Paid Service" not in partial_page.data
    assert b"Unpaid Service" in unpaid_page.data
    assert b"Paid Service" not in unpaid_page.data


def test_invoice_register_date_filters_and_clear_filters(app, authenticated_client):
    with app.app_context():
        patient = Patient(full_name="Date Test", phone="9000000003")
        db.session.add(patient)
        db.session.flush()

        db.session.add_all([
            Invoice(
                patient_id=patient.id,
                description="Older Invoice",
                subtotal_paise=10000,
                gst_paise=0,
                total_paise=10000,
                created_at=__import__("datetime").datetime(2026, 1, 10),
            ),
            Invoice(
                patient_id=patient.id,
                description="Newer Invoice",
                subtotal_paise=20000,
                gst_paise=0,
                total_paise=20000,
                created_at=__import__("datetime").datetime(2026, 2, 10),
            ),
        ])
        db.session.commit()

    response = authenticated_client.get(
        "/billing?date_from=2026-02-01&date_to=2026-02-28"
    )
    assert b"Newer Invoice" in response.data
    assert b"Older Invoice" not in response.data
    assert b"Clear filters" in response.data
    assert b"Older Invoice" in authenticated_client.get("/billing").data
