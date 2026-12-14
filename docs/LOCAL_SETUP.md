# Local setup and running MediFlow on another laptop

MediFlow can run on another developer laptop. The recommended setup is
Docker Compose with PostgreSQL. Each laptop has its own environment and
database; this does not automatically copy data from another installation.

## Requirements

- Git
- Docker Engine and Docker Compose plugin
- Windows users can use WSL 2 with Docker Desktop, or a Linux environment

Python 3.12+ is optional when using Docker Compose. It is needed only for
the alternative Python development setup.

## Recommended: Docker Compose

Clone the repository:

```bash
git clone https://github.com/nikhilyede/mediflow-hospital-management.git
cd mediflow-hospital-management
```

Create a private environment file and replace all sample values with unique,
strong values:

```bash
cp .env.example .env
```

Set at least `SECRET_KEY` and `POSTGRES_PASSWORD` in `.env`.
Set a unique `GRAFANA_PASSWORD` if you plan to use monitoring.
Never commit `.env` or share production secrets.

Build and start the application:

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 app
```

Open:

- MediFlow: http://127.0.0.1:8001

The Docker entrypoint runs `flask --app run.py init-db` before Gunicorn
starts. It creates missing tables and applies limited, additive `is_active`
column updates to the user, patient, and doctor tables when needed. Existing
records are preserved. This is not a general-purpose database migration
framework.

For a brand-new database only, create an administrator:

```bash
docker compose exec app flask --app run.py create-admin
```

Optionally load demo records into a new database:

```bash
docker compose exec app flask --app run.py seed-demo
```

Do not run demo seeding against a database containing real or existing records.

Stop the containers without deleting database data:

```bash
docker compose down
```

**Do not run `docker compose down -v`** unless you intentionally want to
delete the local PostgreSQL volume and all data stored in it.

## Optional: Python development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app run.py init-db
flask --app run.py create-admin
python run.py
```

Visit http://127.0.0.1:5001.

The default local SQLite database is `instance/mediflow.db`.
This is separate from the PostgreSQL database used by Docker Compose.

## Existing installations and data

Every laptop has its own database and persistent storage. Cloning the Git
repository copies application code, not patient records, invoices, users,
passwords, or database volumes.

Back up the relevant database before updates or migrations. Do not initialize,
seed, or replace an existing database unless you understand the effect.

## Useful commands

```bash
docker compose ps
docker compose logs -f app
docker compose exec app flask --app run.py routes
docker compose run --rm --no-deps --entrypoint python app -m pytest -q -p no:cacheprovider
curl -i http://127.0.0.1:8001/health
curl -i http://127.0.0.1:8001/ready
```
