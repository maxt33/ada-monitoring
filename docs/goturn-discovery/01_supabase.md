# GoTurn discovery — Supabase (schema + RLS + key tables)

**Status:** template — populate from your Supabase project before locking Task 8 ingest or Task 9 rules.

## Project

| Field | Value |
|-------|--------|
| Supabase project ref | _paste_ |
| Region | _paste_ |
| Postgres version | _paste_ |

## Public schema — tables used by app

Run in SQL editor or `psql` (redact PII in samples):

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema IN ('public', 'auth')
ORDER BY 1, 2;
```

_Paste result or attach CSV._

## Critical columns (turns, users, media)

Document the **actual** table names for:

- Turn / session / game entity: `table=___` PK `___` FKs `___`
- User / profile: `table=___`
- Photo / media / storage pointers: `table=___`

| Logical entity | Physical table | PK | Notes |
|----------------|------------------|-----|--------|
| Turn | | | |
| User | | | |
| Photo | | | |

## RLS

Which tables have RLS enabled? Any policies that affect server-side service role vs anon?

## Row counts (sanity)

| Table | Approx rows | Notes |
|-------|---------------|--------|
| | | |

## Ingest contract for Task 8

What JSON shape can we safely emit into `monitoring_snapshots.payload` from Supabase without leaking PII? (field list)

---

_Reviewer: sign off with name + date when this matches production._
