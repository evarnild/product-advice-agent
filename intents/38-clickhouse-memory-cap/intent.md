<!-- generated-by: product-advice-agent/intent@0.3.0 -->
# §38 — Let ClickHouse size its own memory cap from the container limit

**Type:** adjustment
**Originator:** me (the owner): "my langfuse deployment seems to have problem, can you troubleshoot", then "yes, open the intent and run the truncate"
**Source:** intents/21-clickhouse-low-memory (its assumption: "a heavy UI query could hit the 1 GB cap, and the fix would be raising it, not removing it")

## Problem

On 2026-12-09 the local Langfuse was down: `langfuse-web` had restarted 171
times. On each start it checks the ClickHouse migrations, and ClickHouse
refused the query (`SHOW TABLES FROM "default" LIKE 'schema_migrations'`) with
`MEMORY_LIMIT_EXCEEDED: current RSS: 1.09 GiB, maximum: 1.00 GiB`. ClickHouse
itself had locked up: it refused every query, diagnostics included, while
it was tracking only about 229 MiB.

The 1 GiB `max_server_memory_usage` from §21 is too close to what ClickHouse
counts at rest. ClickHouse checks the cap against its resident memory, and
that figure includes the memory-mapped program file. One minute after a
clean restart, with no load:

- `MemoryResident` (what the cap is checked against): 878 MiB
- the container's real use (`CGroupMemoryUsed`, `docker stats`): 430–500 MiB
- `MemoryTracking` (queries and merges): 69 MiB

So the server starts about 150 MiB below its own cap. The cap has hurt since
§21 went live: `clickhouse-server.err.log` holds 84,690 `MEMORY_LIMIT_EXCEEDED`
errors from 2026-11-21 11:07 on, mostly failed `system.query_log` flushes and
background merges. On 2026-12-09 resident memory went over the cap and
ClickHouse stopped answering. Restarting ClickHouse, then `langfuse-web`, brought the stack back,
but only until resident memory drifts back over the cap.

## Outcome

- `infra/langfuse/clickhouse/low-memory.xml` no longer sets
  `max_server_memory_usage`, so ClickHouse uses its default
  (`max_server_memory_usage_to_ram_ratio` 0.9 of the container's 1500m,
  about 1.32 GiB). `system.server_settings` shows that value after
  `up -d`. The container's `mem_limit: 1500m` stays, so ClickHouse still
  uses no more than §21 allowed.
- After the stack has been up for at least a day, with an `advisor-eval`
  run traced, `clickhouse-server.err.log` has no new
  `MEMORY_LIMIT_EXCEEDED`, `langfuse-web` has not restarted, and the traces
  open in the UI (the live check, rule 1, `infra/`).
- The guard test and README.md "Memory" note describe the new cap.

## Constraints

- Configuration only: no image change (ADR 0001, `npm run check:pins`), no
  change to `mem_limit`, no new dependency, nothing in `src/`.
- No data loss: the `langfuse_clickhouse_data` volume is untouched.
- §21's other settings stay: the nine log tables stay removed, `query_log`
  stays, and the mark caches and the zero uncompressed cache keep their sizes.
- Local only and bound to localhost as today; no secret in any changed file.
- Out of scope: the one-off `TRUNCATE` of the old `system.*` log tables. The
  owner asked for it, and it was run on 2026-12-09 outside this change
  (`text_log`, `asynchronous_metric_log`, `metric_log`, `part_log`,
  `processors_profile_log`, `opentelemetry_span_log`; about 440 MB of disk
  freed). Also out of scope: WSL's own memory limits and the
  web/worker caps (§23).

## Type-specific questions

### Adjustment
- **Exactly what changes:**
  - `infra/langfuse/clickhouse/low-memory.xml`: delete the
    `<max_server_memory_usage>1073741824</max_server_memory_usage>` line,
    and add a comment that the default ratio (0.9 of the container
    limit) applies;
  - `tests/test_compose.py`
    (`test_low_memory_config_trims_logs_and_caps_memory`): assert that
    `max_server_memory_usage` is absent, not that it is `1073741824`.
    `test_clickhouse_is_capped_and_mounts_the_low_memory_config` keeps
    `mem_limit: 1500m` covered;
  - README.md "Memory": the cap is 90% of the 1500m container limit
    (about 1.3 GB), not 1 GB.
- **Blast radius:** 3 files, about 10 lines, no core code. `infra/` owes a
  live check (rule 1).

## Assumptions I made

- **Remove the explicit value instead of raising it.** A fixed number
  (say 1.3 GiB) would work as well. The ratio keeps the cap correct if
  `mem_limit` changes later. If you prefer an explicit value, it is one line
  either way.
- **About 1.32 GiB is enough headroom**: roughly 450 MiB above the 878 MiB
  idle baseline, for a few thousand traces. If it locks up again, the next
  step is raising `mem_limit` (for example to 2g), not removing it.
- **Adjustment, not fix.** It does repair an outage that §21's value caused,
  and a fix would carry `follows_up: 21`. But the change is one config value
  and a test line, which fits an adjustment's size, and §21 named this exact
  remedy in advance. `links:` points to §21 instead.
- Tier: the path table decides (`infra/` and `tests/` are not in the
  Reviewed list); `review_tier` left empty.
- An adjustment needs no spec or plan: `intent_accepted` is its gate.
