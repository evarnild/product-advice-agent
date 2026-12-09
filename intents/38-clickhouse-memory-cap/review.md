<!-- generated-by: product-advice-agent/review@0.2.0 -->
# §38 review — Let ClickHouse size its own memory cap from the container limit

verdict: attest
tier: attested
reviewed-commit: e6a8135
main: b6612a6
round: 1
sampled: no
run: auto
live-check: owed

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass |
| 3 | Behaviour against the intent | pass (eval run not owed) |
| 4 | Tests prove the behaviour, not only pass | findings (2, LOW, not rework) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass (list empty) |

**Pass 1.** `git diff main...adjust/38-clickhouse-memory-cap` touches 4 files:
`infra/langfuse/clickhouse/low-memory.xml`, `tests/test_compose.py`,
`README.md` and `intents/38-clickhouse-memory-cap/metadata.yml` (status
`in-review`, `auto_round: 1`): exactly the three files the intent names under
"Exactly what changes", plus the metadata. low-memory.xml: the
`<max_server_memory_usage>1073741824</max_server_memory_usage>` line is gone,
replaced by a comment that the default ratio 0.9 applies to `mem_limit 1500m`,
about 1.32 GiB. Test renamed to
`test_low_memory_config_trims_logs_and_leaves_the_memory_cap_to_clickhouse`,
asserting `root.find("max_server_memory_usage") is None`. README "Memory": "capped
by the container's 1500m limit, and sizes its own server memory at 90% of that
(about 1.3 GB, its default ratio)". Constraints: nothing in `src/`; `mem_limit:
1500m` unchanged (compose file not in the diff); image pins unchanged (`npm run
check:pins` exit 0); the nine log-table removals, the absent `query_log`,
`mark_cache_size` 268435456, `index_mark_cache_size` 67108864 and
`uncompressed_cache_size` 0 are byte-identical to main; no dependency change. No
unplanned scope.

**Pass 3.** Outcome bullets 1 and 3 are met in the files; bullet 1's runtime half
(`system.server_settings` shows the value) and bullet 2 (a day without
`MEMORY_LIMIT_EXCEEDED`) are the live check. `uv run advisor-analysis owes-run
--base main`: "not owed (no listed path changed)".

**Pass 5.** No model or network; the test is plain XML/text parsing, no Docker.

**Pass 6.** 1500 MiB × 0.9 = 1350 MiB = 1.318 GiB, matching the XML comment's
"about 1.32 GiB". README "about 1.3 GB" means GiB (1.42 GB decimal), consistent
with the README's existing GB usage (e.g. "capped at 1 GB" for `mem_limit: 1g`
on web/worker): a nit, not a finding. The intent's idle figures (878 MiB
resident, 84,690 errors) are the owner's measurements (Not checked).

**Pass 7.** Grepped every `*.md`, `*.xml`, `*.yml`, `*.py`, `*.mjs` outside
`intents/` for `1 GB`, `1 GiB`, `1073741824`, `max_server_memory`, and `docs/`
for ClickHouse memory mentions: no stale mention of the 1 GB ClickHouse cap. The
remaining "1 GB" (`README.md:124`) is the §23 web/worker cap, correct.
`CLAUDE.md` does not describe the ClickHouse cap.

**Pass 8.** No secret, token or user data in the diff; the only `--password`
match is a pre-existing README context line using `"$CLICKHOUSE_PASSWORD"`. Ruff
and format clean; no warning cap touched.

## Type check

```
> product-advice-agent@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 38, adjustment)
  note:  3 file(s), 15 line(s) changed outside intents/.
exit: 0
```

## Mutation results (pass 4)

Each mutant applied to a byte-copy, confirmed applied, full pytest suite (1135
tests), restored by copy.

| Mutant | Target | Result | Killing test |
| --- | --- | --- | --- |
| M1 reintroduce `<max_server_memory_usage>1073741824</…>` | low-memory.xml:16 (removed line) | killed | `test_low_memory_config_trims_logs_and_leaves_the_memory_cap_to_clickhouse` |
| M2 explicit `max_server_memory_usage` 1417339207 | low-memory.xml:16 | killed | same |
| M3 add `<max_server_memory_usage_to_ram_ratio>0.5</…>` | low-memory.xml:16 | **survived** | — |
| M4 `max_server_memory_usage` 0 | low-memory.xml:16 | killed | same |
| M5 drop `<text_log remove="1"/>` | low-memory.xml:4 | killed | same |
| M6 add `<query_log remove="1"/>` | low-memory.xml:3 | killed | same |
| M7 `mark_cache_size` → 5368709120 | low-memory.xml:13 | **survived** | — |
| M8 `index_mark_cache_size` → 1073741824 | low-memory.xml:14 | **survived** | — |
| M9 `uncompressed_cache_size` → 8589934592 | low-memory.xml:15 | **survived** | — |
| M10 `mem_limit: 1500m` → `2g` | docker-compose.yml:83 | killed | `test_clickhouse_is_capped_and_mounts_the_low_memory_config` |
| M11 remove `mem_limit: 1500m` | docker-compose.yml:83 | killed | same |
| M12 add `<background_pool_size>4</…>` | low-memory.xml | killed | `test_low_memory_config_trims_logs_and_leaves_the_memory_cap_to_clickhouse` |

M1 proves the new test fails against main's config (red before green). The one
changed behavioural line's mutants (M1, M2, M4) are all killed. M3 is a gap in
the new claim; M7–M9 sit on unchanged §21 lines.

## Findings

- **LOW** `tests/test_compose.py:127`: README and the XML comment claim the cap
  is "90% of the container limit (default ratio)", but the test proves only that
  the fixed cap is absent: M3 (adding `max_server_memory_usage_to_ram_ratio`
  0.5) survives. The test is exactly what the intent asked for, so not rework.
  Worth a look: `assert root.find("max_server_memory_usage_to_ram_ratio") is
  None` next to line 127 kills M3.
- **LOW** `tests/test_compose.py:120-129` (pre-existing since §21): the intent's
  constraint says the mark caches and the zero uncompressed cache "keep their
  sizes", but no test pins them (M7, M8, M9 survive). These lines are
  byte-identical to main, so not a §38 defect. Worth a look, here or in a
  follow-up: assert the three values.

No finding needs rework or a decision.

## Not checked

- Whether ClickHouse 26.3.62.3 in this container sees the cgroup limit (1500m)
  as its RAM and applies the 0.9 ratio to it. No Docker was run. If it read the
  WSL VM's RAM instead, the cap would be 0.9 × VM RAM and `mem_limit` the only
  bound. The live check settles it.
- Whether ~470 MiB headroom (1350 MiB cap against 878 MiB idle resident) holds
  under load, and whether the kernel OOM-killer acts before ClickHouse's own cap
  (intent outcome 2, the day-long live run).
- The owner's live-stack measurements in intent.md (878 MiB resident, 430–500
  MiB cgroup, 69 MiB tracking, 84,690 errors, 171 restarts): taken on trust.
- The one-off TRUNCATE of 2026-12-09: out of scope, not verifiable from the repo.

## Live check

- owed: rule 1, the diff touches `infra/` (`infra/langfuse/clickhouse/low-memory.xml`);
  also covers the first two Not-checked items.
- steps:
  1. Before the restart, note the error count:
     `docker compose -f infra/langfuse/docker-compose.yml exec clickhouse sh -c 'grep -c MEMORY_LIMIT_EXCEEDED /var/log/clickhouse-server/clickhouse-server.err.log'`.
  2. With the branch's config in place (the worktree, or main after merge):
     `docker compose -f infra/langfuse/docker-compose.yml up -d`, then
     `docker compose -f infra/langfuse/docker-compose.yml restart clickhouse langfuse-web langfuse-worker`.
  3. The cap ClickHouse chose:
     `docker compose -f infra/langfuse/docker-compose.yml exec clickhouse sh -c 'grep "max_server_memory_usage" /var/log/clickhouse-server/clickhouse-server.log | tail -1'`,
     and `SELECT name, value FROM system.server_settings WHERE name LIKE 'max_server_memory_usage%'` via `clickhouse-client`.
  4. With the three `LANGFUSE_*` variables set, run `uv run advisor-eval` once.
  5. After at least a day: repeat step 1's count;
     `docker inspect -f '{{.RestartCount}}' $(docker compose -f infra/langfuse/docker-compose.yml ps -q langfuse-web)`;
     open http://127.0.0.1:3000 and a few of the eval run's traces.
- you should see: step 3 a startup line like "max_server_memory_usage was set to
  1.32 GiB (1.46 GiB available * 0.90 max_server_memory_usage_to_ram_ratio)",
  with "available" about 1.46 GiB (the container limit, not the WSL VM's RAM),
  and server_settings showing ratio 0.9 and no fixed 1073741824; step 5 the
  `MEMORY_LIMIT_EXCEEDED` count unchanged from step 1, `langfuse-web` restart
  count 0 since step 2, and the eval traces opening in the UI.

## Eval run

- not owed (no listed path): `uv run advisor-analysis owes-run --base main`
  printed "not owed (no listed path changed)". **Coordinator, re-run**: same.

## Verified myself vs. taken on trust

- Reviewer, in worktree `C:/Users/eric/src/product-advice-agent-wt/38-clickhouse-memory-cap`
  (HEAD e6a8135; main b6612a6, contained in the branch):
  - `npm run verify`: exit 0 (kit 500/500; ruff clean; 252 files formatted;
    mypy no issues in 34 files; pytest 1135 passed).
  - `npm run check:intent`: PASS (above).
  - `npm run check:pins`: exit 0 (minio behind latest, not a failure).
  - `uv run advisor-analysis owes-run --base main`: not owed.
  - `npm run sdlc:scan -- --sample-due auto --exclude 38`: sampled: no.
  - The 12 mutants above; the pass 7 greps; the 1500 × 0.9 arithmetic; the full
    diff read with the constraint checks. No remote branch exists; nothing pushed.
  - Mutation hygiene: restored by copy, `cmp` against backups, `git status --short` empty.
- **Coordinator, re-run** (same worktree, e6a8135):
  - `npm run verify`: exit 0, pytest 1135 passed — matches.
  - `npm run check:intent`: PASS, 3 files, 15 lines — matches.
  - `uv run advisor-analysis owes-run --base main`: not owed — matches.
  - Surviving mutants M3, M7, M8, M9: each survived the full suite (1135 passed) — matches.
  - Control M5: killed by `test_low_memory_config_trims_logs_and_leaves_the_memory_cap_to_clickhouse` — matches.
  - Restored by copy; `cmp` equal; `git status --short` clean.
- Taken on trust: the intent's live-stack measurements and incident history. No
  Docker run, no model called.
- Tier: Attested by the path table (`infra/` config and `tests/`); `review_tier`
  empty; no CRITICAL or HIGH finding raises it. The implementer's final report
  was empty, so nothing of it was relied on.
