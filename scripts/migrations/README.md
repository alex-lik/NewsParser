# NewsParser migrations

Apply each migration file in order with:

```bash
PGPASSWORD=$(grep POSTGRES_PASSWORD /home/dev/NewsParser/.env | cut -d= -f2) \
  psql -h 127.0.0.1 -p 5440 -U newsuser -d news_aggregator \
  -f scripts/migrations/00X_*.sql
```

(Use `postgres` host when running inside Docker.)

## Applied migrations

| File | Description |
|---|---|
| `001_add_schedule_cron.sql` | Adds `schedule_cron TEXT` and `schedule_enabled BOOLEAN` columns to `sources` table for per-source scheduling. |

## How to add a new migration

1. Pick the next number: `00X_short_description.sql`
2. Use `IF NOT EXISTS` / `IF EXISTS` everywhere possible so the migration is idempotent
3. Add a `COMMENT ON` for new columns
4. Test on a local DB before committing
