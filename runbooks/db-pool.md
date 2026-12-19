# Runbook: DbPoolSaturated (ticket)

**Meaning:** more than 80% of DB connections are in use for 5 minutes.

1. Check `db_pool_in_use` against `db_pool_size`.
2. Find slow queries (trace spans with long SELECT or pg_sleep).
3. Do not only raise the pool size: confirm pool size x replicas < PostgreSQL max_connections.
4. Long term: fix the slow query, add an index, consider PgBouncer.
