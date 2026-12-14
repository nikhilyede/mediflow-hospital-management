# PostgreSQL Backup and Restore

This guide documents manual PostgreSQL backup and restore verification
for MediFlow Docker Compose and Kubernetes deployments.

## Important precautions

- Store backups outside the Git repository.
- Restrict access to backup files; they may contain sensitive records.
- Never commit backups, `.env` files, passwords or Kubernetes credentials.
- Do not delete PostgreSQL persistent volumes to perform a restore.
- Never use `docker compose down -v` as a backup or recovery procedure.
- Restore tests below use a separate database and do not replace the active
  MediFlow database.
- These procedures are manual; they do not configure scheduled backups.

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

## 5. Operational recommendations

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
