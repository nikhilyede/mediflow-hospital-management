# Database Backup and Restore

This guide documents manual SQLite and PostgreSQL backup and restore
verification for MediFlow local development, Docker Compose, and Kubernetes.

## Important precautions

- Store backups outside the Git repository.
- Restrict access to backup files; they may contain sensitive records.
- Never commit backups, `.env` files, passwords or Kubernetes credentials.
- Do not delete PostgreSQL persistent volumes to perform a restore.
- Never use `docker compose down -v` as a backup or recovery procedure.
- Restore tests below use a separate database and do not replace the active
  MediFlow database.
- These procedures are manual; they do not configure scheduled backups.

## Local SQLite backup and restore test

This applies to Python local development when using the default
`instance/mediflow.db` SQLite database. It does not apply to Docker Compose
or Kubernetes PostgreSQL.

Create a protected backup directory and use Python's SQLite backup API.
This is safer than copying a database file while the application may be
running.

    mkdir -p "$HOME/mediflow-backups"
    chmod 700 "$HOME/mediflow-backups"

    BACKUP_FILE="$HOME/mediflow-backups/mediflow-sqlite-$(date +%Y%m%d-%H%M%S).db"

    python3 - "$BACKUP_FILE" <<'PYTHON'
    import sqlite3
    import sys
    from pathlib import Path

    source_path = Path("instance/mediflow.db")
    backup_path = Path(sys.argv[1])

    if not source_path.is_file():
        raise SystemExit(f"SQLite database not found: {source_path}")

    source = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True)
    destination = sqlite3.connect(backup_path)
    try:
        source.backup(destination)
        result = destination.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise SystemExit(f"Backup integrity check failed: {result}")
    finally:
        destination.close()
        source.close()
    PYTHON

    chmod 600 "$BACKUP_FILE"
    test -s "$BACKUP_FILE" && ls -lh "$BACKUP_FILE"

To test restoration, set `BACKUP_FILE` to the path of an existing
SQLite backup. The procedure refuses to overwrite an existing test file
and never replaces the active SQLite database.

    BACKUP_FILE="$HOME/mediflow-backups/your-sqlite-backup.db"
    test -s "$BACKUP_FILE" || exit 1

    TEST_DB="$HOME/mediflow-backups/mediflow-sqlite-restore-test-$(date +%Y%m%d-%H%M%S).db"

    python3 - "$BACKUP_FILE" "$TEST_DB" <<'PYTHON'
    import sqlite3
    import sys
    from pathlib import Path

    backup_path = Path(sys.argv[1])
    test_path = Path(sys.argv[2])

    if not backup_path.is_file():
        raise SystemExit("Backup file does not exist.")
    if test_path.exists():
        raise SystemExit("Test database already exists; choose another path.")

    source = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
    destination = sqlite3.connect(test_path)
    try:
        source.backup(destination)
        result = destination.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise SystemExit(f"Restore integrity check failed: {result}")
        print("SQLite restore test passed.")
    finally:
        destination.close()
        source.close()
    PYTHON

Review the test database before removing it. Keep the original backup.
Do not point the running application at the test database.

## 1. Docker Compose backup

Run from the repository directory:

    cd ~/mediflow-hospital-management
    mkdir -p "$HOME/mediflow-backups"
    chmod 700 "$HOME/mediflow-backups"

    BACKUP_FILE="$HOME/mediflow-backups/mediflow-compose-$(date +%Y%m%d-%H%M%S).dump"

    docker compose exec -T db sh -c \
      'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
      > "$BACKUP_FILE"

    chmod 600 "$BACKUP_FILE"
    test -s "$BACKUP_FILE" && ls -lh "$BACKUP_FILE"

The backup uses PostgreSQL custom format, which can be restored with
`pg_restore`.

## 2. Docker Compose restore test

Set `BACKUP_FILE` to the path of an existing backup. Confirm the test
database does not already exist before creating it.

    BACKUP_FILE="$HOME/mediflow-backups/your-backup-file.dump"
    test -s "$BACKUP_FILE" || exit 1

    docker compose exec db sh -c \
      'createdb -U "$POSTGRES_USER" mediflow_restore_test'

    docker compose exec -T db sh -c \
      'pg_restore -U "$POSTGRES_USER" -d mediflow_restore_test --no-owner --no-privileges --exit-on-error' \
      < "$BACKUP_FILE"

    docker compose exec db sh -c \
      'psql -U "$POSTGRES_USER" -d mediflow_restore_test -c "\dt"'

This verifies restoration into a separate database. It does not replace
the active `mediflow` database.

After reviewing the test database, remove only that test database if
you no longer need it:

    docker compose exec db sh -c \
      'dropdb -U "$POSTGRES_USER" mediflow_restore_test'

## 3. Kubernetes PostgreSQL backup

The documented Kubernetes deployment uses the PostgreSQL StatefulSet
pod `mediflow-postgres-0` in namespace `mediflow`.

    mkdir -p "$HOME/mediflow-backups"
    chmod 700 "$HOME/mediflow-backups"

    BACKUP_FILE="$HOME/mediflow-backups/mediflow-k8s-$(date +%Y%m%d-%H%M%S).dump"

    minikube kubectl -- exec -n mediflow mediflow-postgres-0 -- sh -c \
      'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
      > "$BACKUP_FILE"

    chmod 600 "$BACKUP_FILE"
    test -s "$BACKUP_FILE" && ls -lh "$BACKUP_FILE"

## 4. Kubernetes restore test

Set `BACKUP_FILE` to an existing backup. Confirm the test database
does not already exist before creating it.

    BACKUP_FILE="$HOME/mediflow-backups/your-backup-file.dump"
    test -s "$BACKUP_FILE" || exit 1

    minikube kubectl -- exec -n mediflow mediflow-postgres-0 -- sh -c \
      'createdb -U "$POSTGRES_USER" mediflow_restore_test'

    minikube kubectl -- exec -i -n mediflow mediflow-postgres-0 -- sh -c \
      'pg_restore -U "$POSTGRES_USER" -d mediflow_restore_test --no-owner --no-privileges --exit-on-error' \
      < "$BACKUP_FILE"

    minikube kubectl -- exec -n mediflow mediflow-postgres-0 -- sh -c \
      'psql -U "$POSTGRES_USER" -d mediflow_restore_test -c "\dt"'

After reviewing the test database, remove only that test database if
you no longer need it:

    minikube kubectl -- exec -n mediflow mediflow-postgres-0 -- sh -c \
      'dropdb -U "$POSTGRES_USER" mediflow_restore_test'

## 5. AWS RDS backup considerations

The Terraform configuration for the AWS RDS PostgreSQL instance currently
sets `backup_retention_period = 1`. This provides a one-day automated
backup retention period; it is not a long-term backup strategy.

The configuration also sets:

- `skip_final_snapshot = true`: Terraform does not automatically create
  a final snapshot when the RDS instance is deleted.
- `deletion_protection = false`: RDS deletion protection is disabled.

**Important:** Destroying the Terraform infrastructure without first
creating and verifying a separate RDS snapshot can permanently delete
the database and its data.

Before destroying an environment with an active RDS instance, follow
the snapshot creation and verification procedure in
[AWS cleanup and RDS snapshot instructions](AWS_CLEANUP.md).

Do not assume that the local Docker Compose or Minikube backup procedures
in this guide back up the AWS RDS database. They operate on separate
database instances.

## 6. Operational recommendations

- Keep multiple dated backups in a protected location.
- Store important copies outside the development machine.
- Periodically restore a backup into a separate test database.
- Record backup dates and restore-test results.
- A successful backup command alone does not prove recoverability.
- Production environments need scheduled backups, retention policies,
  encryption, off-site storage and tested recovery procedures.

## Persistent storage

Docker Compose stores PostgreSQL data in the `postgres_data` volume.
Kubernetes stores PostgreSQL data in a persistent volume claim.

A logical database dump is an independent backup. It does not replace
persistent storage or a tested disaster-recovery strategy.
