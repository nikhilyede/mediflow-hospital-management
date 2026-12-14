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
# Apply additive schema updates to an existing PostgreSQL volume
docker compose exec app flask --app run.py init-db
```

The app is published on `127.0.0.1:8001` on the host and port `8000` inside the container. Open `http://127.0.0.1:8001`. PostgreSQL is reachable only on the internal Compose network. Data persists in `postgres_data`.

## Admin and demo data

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

For an existing Compose database, run `flask --app run.py init-db` inside the app container after deploying the updated image. This creates missing tables and applies limited, additive `is_active` column updates to the user, patient, and doctor tables when needed. Existing rows are preserved. This is not a general-purpose database migration framework and does not handle arbitrary schema changes. Do not remove the PostgreSQL volume.
