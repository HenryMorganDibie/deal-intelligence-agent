-- Make store_version() cheap again.
--
-- store_version(secret, p_since) is polled by the API to learn whether the stored deals and events changed. It only
-- needs a row count and the latest updated_at for each table, but the existing indexes do not hold both the filter
-- column and updated_at, so Postgres reads every heap page of both tables (about 10 MB of wide jsonb rows) to answer
-- it. Measured on production on 29 December 2026: the query executed in about 1.0 s with every page already cached
-- (deals 750 ms, events 267 ms), and 85 of 196 calls in 24 hours took about 2 s end to end.
--
-- A btree on (filter column, updated_at) lets the same query be answered by an index-only scan over a few dozen small
-- index pages instead of over every table page. The function itself is unchanged.
--
-- The extra indexes add a little work to each insert or update on these two tables, which hold under 10,000 rows
-- each. Plain CREATE INDEX takes a short write lock on a table this small; the migration runs in one transaction.
--
-- To undo:
--   drop index if exists public.deals_announced_updated_idx;
--   drop index if exists public.events_day_updated_idx;

create index if not exists deals_announced_updated_idx on public.deals (announced, updated_at);
create index if not exists events_day_updated_idx on public.events (day, updated_at);

-- Fresh planner statistics, so the new indexes are chosen straight away. Index-only scans also depend on the
-- visibility map, which autovacuum keeps current.
analyze public.deals;
analyze public.events;
