#!/usr/bin/env python3
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from app import create_app, db
from app.models import User, Patient, Doctor, Appointment, Invoice, Payment

SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/source.sqlite3")

TABLES = {
    "user": (User, ["id", "username", "password_hash", "role"]),
    "patient": (Patient, ["id", "full_name", "phone", "email", "created_at", "is_active"]),
    "doctor": (Doctor, ["id", "name", "specialty", "is_active"]),
    "appointment": (Appointment, ["id", "patient_id", "doctor_id", "scheduled_at", "status"]),
    "invoice": (Invoice, ["id", "patient_id", "description", "subtotal_paise",
                          "gst_paise", "total_paise", "created_at"]),
    "payment": (Payment, ["id", "invoice_id", "amount_paise", "method", "created_at"]),
}

DATETIME_FIELDS = {
    "patient": {"created_at": True},
    "doctor": {},
    "appointment": {"scheduled_at": False},
    "invoice": {"created_at": True},
    "payment": {"created_at": True},
}

def parse_datetime(value, timezone_aware):
    if value is None:
        return None
    if isinstance(value, datetime):
        result = value
    else:
        result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

    if timezone_aware and result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    elif not timezone_aware and result.tzinfo is not None:
        result = result.astimezone(timezone.utc).replace(tzinfo=None)
    return result

def main():
    if not SOURCE.is_file():
        raise SystemExit(f"SQLite backup not found: {SOURCE}")

    source = sqlite3.connect(f"file:{SOURCE.resolve()}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row

    violations = source.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise SystemExit("Source SQLite database has foreign-key violations. Migration stopped.")

    source_rows = {}
    for table, (model, fields) in TABLES.items():
        source_rows[table] = [
            dict(row) for row in source.execute(f'SELECT * FROM "{table}"')
        ]

    source.close()

    counts = {table: len(rows) for table, rows in source_rows.items()}
    print("Source record counts:", counts)

    app = create_app()
    with app.app_context():
        db.create_all()
        db.session.remove()

        with db.session.begin():
            # Never merge into or overwrite an existing PostgreSQL database.
            for table, (model, _) in TABLES.items():
                existing = db.session.query(model).count()
                if existing:
                    raise SystemExit(
                        f"Migration stopped: PostgreSQL table {table} already has records."
                    )

            # Import in foreign-key dependency order.
            for table, (model, fields) in TABLES.items():
                objects = []
                for row in source_rows[table]:
                    values = {field: row[field] for field in fields}

                    for field, aware in DATETIME_FIELDS.get(table, {}).items():
                        values[field] = parse_datetime(values[field], aware)

                    if table in ("patient", "doctor"):
                        values["is_active"] = bool(values["is_active"])

                    objects.append(model(**values))

                db.session.add_all(objects)
                db.session.flush()
                print(f"Imported {table}: {len(objects)} records")

            # Reset PostgreSQL-generated ID sequences to the imported IDs.
            for table in TABLES:
                db.session.execute(text(
                    f"""SELECT setval(
                        pg_get_serial_sequence('public."{table}"', 'id'),
                        COALESCE(MAX(id), 1),
                        MAX(id) IS NOT NULL
                    ) FROM "{table}" """
                ))

            # Verify every target table before committing.
            target_counts = {
                table: db.session.query(model).count()
                for table, (model, _) in TABLES.items()
            }

            if target_counts != counts:
                raise RuntimeError(
                    f"Record count mismatch. Source={counts}, Target={target_counts}"
                )

        print("\nMigration committed successfully.")
        print("Verified PostgreSQL record counts:", counts)
        print("Original SQLite database and backup were not modified.")

if __name__ == "__main__":
    main()
