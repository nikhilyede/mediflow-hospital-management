# Docker and Compose

## Image design

The Dockerfile uses Python 3.12 slim, installs pinned dependencies, runs Gunicorn, exposes port 8000, includes a health check, and runs as a non-root user. `.dockerignore` excludes local virtual environments, Git data, SQLite files, and environment secrets.

## Start

```bash
cp .env.example .env
# Set unique SECRET_KEY and POSTGRES_PASSWORD values in .env
docker compose up --build -d
docker compose ps
docker compose logs -f app
```

The app is published on `127.0.0.1:8001` on the host and port `8000` inside the container. Open `http://127.0.0.1:8001`. PostgreSQL is reachable only on the internal Compose network. Data persists in `postgres_data`.

This PostgreSQL database is independent of the local SQLite database and the Kubernetes PostgreSQL database. Data is not automatically synchronized between environments.

## Admin and optional demo data

Create the first administrator for a fresh installation. Seed demo data only
if you intentionally want sample records in that environment. Do not rerun
demo seeding against an environment containing records you want to preserve.

```bash
docker compose exec app flask --app run.py create-admin
docker compose exec app flask --app run.py seed-demo
```

## Operations

```bash
docker compose logs --tail=100 app
docker compose exec app flask --app run.py routes
docker compose down
```

`docker compose down` preserves named volumes. `docker compose down -v` deletes the database volume and should be treated as destructive. A Compose PostgreSQL database is separate from the developer's local SQLite database; no patient rows are copied automatically.

The application entrypoint runs `flask --app run.py init-db` before Gunicorn starts, including when an updated image starts against an existing Compose database. This creates missing tables and applies limited, additive `is_active` column updates to the user, patient, and doctor tables when needed. Existing rows are preserved. This is not a general-purpose database migration framework and does not handle arbitrary schema changes. Back up the database before upgrades and do not remove the PostgreSQL volume.
