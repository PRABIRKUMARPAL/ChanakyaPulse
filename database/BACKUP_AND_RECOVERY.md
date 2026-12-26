# Database backup and recovery

ChanakyaPulse production data is stored in the PostgreSQL service defined in
`docker-compose.prod.yml`. Alembic migrations are the source of truth for schema
changes. Never use `docker compose down -v` on a production environment.

## Create a backup

Run from the repository root on the host that runs the production Compose stack:

```bash
mkdir -p backups
docker compose -f docker-compose.prod.yml exec -T postgres sh -c \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' \
  > "backups/chanakya_pulse_$(date -u +%Y%m%dT%H%M%SZ).dump"
```

Keep backups outside the database container and copy them to encrypted,
access-controlled off-host storage. Do not commit backup files or credentials.

## Restore to a new / disposable database

First create a separate target database and verify the backup file. Restore into
a disposable environment before replacing any production database:

```bash
docker compose -f docker-compose.prod.yml exec -T postgres \
  createdb -U "$DB_USER" chanakya_pulse_restore_check
cat backups/chanakya_pulse_YYYYMMDDTHHMMSSZ.dump | \
  docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_restore -U "$DB_USER" -d chanakya_pulse_restore_check --clean --if-exists
```

Replace the example backup filename with the actual file. Validate row counts,
login, portfolio holdings, and transaction history against the expected source.
Do not restore over production until the restore check is successful and an
approved maintenance window is in place.

## Before every production migration

1. Take a fresh backup and confirm the dump file is non-empty.
2. Test the migration against a staging copy.
3. Deploy the application and run `alembic upgrade head`.
4. Verify the API health endpoint and critical read/write flows.
5. Retain the pre-migration backup until post-deployment validation is complete.

A backup is not considered reliable until a restore has been successfully tested.
