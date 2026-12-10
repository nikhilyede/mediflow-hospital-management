# Local development setup

## Requirements

- Python 3.12+
- Git
- WSL Ubuntu or another Linux/macOS environment (Windows users can use WSL)

## Install and run

```bash
git clone https://github.com/nikhilyede/mediflow-hospital-management.git
cd mediflow-hospital-management
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app run.py init-db
flask --app run.py seed-demo
python run.py
```

Visit `http://127.0.0.1:5001`. The default local SQLite database is `instance/mediflow.db`.

## Existing local installation

The update is designed not to delete existing rows or replace the database. Back up `instance/mediflow.db` before applying code updates. Run `flask --app run.py init-db` after applying an update. It creates missing tables and applies the project’s additive patient/doctor active-status migration without deleting existing rows. Back up the SQLite file first.

Keep using the admin account you already created. Only run `flask --app run.py create-admin` for a new database that has no administrator.

## Useful commands

```bash
python -m pytest -q
flask --app run.py routes
curl -i http://127.0.0.1:5001/health
curl -i http://127.0.0.1:5001/metrics
```

The health and metrics endpoints do not require login; the dashboard and `/api/summary` do.


## Administrator account

For a brand-new local database, initialize tables and create the first administrator:

```bash
flask --app run.py init-db
flask --app run.py create-admin
```

The command prompts interactively for a username and password (minimum 12 characters). Passwords are stored as hashes. For an existing installation, keep using the administrator account already created; do not recreate it. Never store passwords in source control.

## Patient and doctor lifecycle

Cancelled appointments do not permanently prevent patient removal. If a patient has only cancelled appointments and no invoices or completed clinical visits, the patient and cancelled appointment rows are deleted together. If clinical or billing history exists, the patient is archived and can be restored; records are retained. Patients with scheduled appointments must have those visits resolved first.

Doctors with appointment history are deactivated when removed from active staff, rather than hard-deleted. They no longer appear in new appointment choices, but historical visits keep their clinician reference. Resolve scheduled appointments before deactivation. Former doctors can be reactivated from the Doctors page.
