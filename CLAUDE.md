# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with
code in this repository.

## Project overview

product-advice-agent: A small product-advice agent for a synthetic electronics catalogue, with evaluation, tracing and guardrails.

The repository holds the AI-native SDLC kit (from ai-sdlc-kit, first built
for heraklios) and the product's walking skeleton: a Python package
`advisor` (`src/advisor/`), managed by `uv`, that answers a question from a
synthetic catalogue through a provider-agnostic model interface, wrapped in
a guardrail seam and traced to a self-hosted Langfuse. The stack and the
reasons are in `docs/decisions/0001-stack.md`.

## Commands

```
npm run verify        # THE check before a change is done: kit tests, then ruff check, ruff format --check, mypy, pytest
npm run check:intent  # does this branch's change match its intent? (intents/README.md)
npm run size:baseline  # measure the size budget; --write rewrites scripts/size-baseline.json (a shrinking change runs it)
npm run sdlc:scan     # the evidence behind docs/sdlc-grid.md
npm run whoami        # who this clone is: <handle>@<computer> (maintainers.yml + git config product-advice-agent.computer); -- --hash prints this clone's line to add
npm run queue         # the intent queue, generated from metadata.yml (--next-id, --json, --no-fetch); nobody edits it
npm run inbox         # everything that waits on a maintainer, ranked, with the words that move it (--json)
npm run hold -- <id>  # take an intent over (its holder, on main and on its branch); -- --check only reports (intents/README.md, "The holder")
npm run push-branch -- <id>  # push the intent's own branch to origin: never forced, never main, never another branch; with reserve-id, the only pushes an agent may make
npm run spawn -- <id> # parallel session for an intent (see "Parallel sessions")
npm run sessions      # what every worktree/session is doing (--json for data, --log for the event tail)
npm run deliver -- <id>  # merge a reviewed intent, bookkeep, push, remove worktree and branch (the /deliver skill)
npm run reserve-id -- <id>  # reserve a new intent's number on origin (the one push /intent makes unasked)
npm run update-branch -- <id>  # merge main into a behind intent branch in its worktree, then verify (never a rebase; exit 0/1/2/3)
npm run stats -- <id>|--all  # elapsed time, owner wait and tokens per phase (--json; the stats.md /deliver commits)
npm run test:kit      # node --test over scripts/*.test.mjs
npm run verify:product  # the product half of verify (uv run ruff/mypy/pytest)
npm run setup:worktree  # uv sync --frozen: installs the product's dependencies
uv run advisor "<question>"  # run the agent (local Ollama by default; ANTHROPIC_API_KEY only for anthropic, see README.md)
uv run advisor-chat [--port N]  # the chat page on http://127.0.0.1:5300 (local, multi-turn; README.md "Chat in a browser")
uv run advisor-analysis generate|view|taxonomy|counts|queue|import|judge|judge-validate  # error analysis on top of the evals (README.md; generate, taxonomy, judge and judge-validate call a model; queue and import need the three LANGFUSE_* variables)
uv run advisor-eval [--repeat N]  # score the agent on evals/cases.jsonl with a real model (README.md "Evaluating answers"; --repeat 1..10 writes N reports; not part of verify)
uv run advisor-analysis paired --a R.. --b R..  # paired statistics for two sides of runs (§39; no model; README.md "Paired statistics for two sides")
uv run advisor-analysis judge-pair|view-pairs|judge-pair-validate  # pairwise judge of two runs (§39; judge-pair and judge-pair-validate call Anthropic; README.md "A pairwise judge for two runs")
uv run advisor-analysis owes-run|baseline|compare|hashes  # does a change owe an eval run; the committed baseline; flips against it; do a report's hashes match the files (no model; README.md "Eval runs")
```

The kit itself needs Node ≥ 22 and nothing else: no `npm install`. The
product needs `uv`. `verify` is **one** command that runs both halves, and
"green on a fresh clone" means green after `npm run setup:worktree` (`uv sync
--frozen`); `npm run spawn` runs that for a new worktree.

## How work flows

`sdlc.md` is the step-by-step version for the owner: intent → spec → plan →
build → review → merge, and what each type requires. If it disagrees with the
rules below or with `intents/README.md` and `REVIEW-POLICY.md`, those win.

- The queue is generated, never hand-kept: `npm run queue` lists every
  intent with its status (from its branch while unmerged, else `main`).
  `OVERVIEW.md` is the short, owner-edited snapshot. Each work item's detail
  lives in `intents/<id>-<slug>/`: intent, spec (features), plan, review
  report, metadata. Read `intents/README.md` for the types, the gates and
  branch naming (`feat/2-…`, `fix/2-…`).
- No code before the plan's gate is recorded in `metadata.yml`.
- `/intent` drafts an intent, `/spec` a feature's spec, `/build-plan` a
  plan, `/review` runs `REVIEW-POLICY.md` and writes `review.md`,
  `/live-check` runs an owed live check with a fresh agent, `/grid`
  refreshes `docs/sdlc-grid.md`, `/spawn` and `/sessions` run parallel work
  (below), `/konmari <id>` tidies a reviewed change before the live check,
  `/drain` (coordinator only) runs `/auto`'s steps for every intent that can
  move, and `/deliver <id>` merges a reviewed intent when a maintainer asks
  (`REVIEW-POLICY.md` → "Merging").
- The `product-advice-agent-implementer` agent builds an approved plan, and the
  `product-advice-agent-reviewer` agent does the adversarial passes for `/review`, and the
  `product-advice-agent-live-checker` agent runs an owed live check.
- The coordinator drafts a spec or plan by spawning `product-advice-agent-spec`
  or `product-advice-agent-plan` (descriptions `§<id> spec` / `§<id> plan`), not by reading the codebase inline, and
  keeps every gate. Each agent writes one file and commits nothing; the
  coordinator compares `git status --short` before and after it (and `git diff --stat`).
- `/auto <id>` (coordinator only) carries one accepted intent through the
  steps above: spec (a feature stops once, for the maintainer's `spec_accepted`),
  plan, spawn, implement, review, and rework, for at most three review
  rounds. The maintainer's `/auto <id>` is a request to record that intent's
  `plan_approved` and nothing else (`intents/README.md` → "Who edits what").
  It stops for the maintainer's questions, a "Needs decision:" finding, an
  `escalate` verdict whose report says `diff-read: needed` (the maintainer reads
  the diff; the next `/auto <id>` goes on), a spec or plan amendment, running out of rounds, the live check, a
  CRITICAL finding, any red it cannot trace, a re-check mismatch or a live check mismatch, a plan that exists unapproved, an open `blocked_by`
  blocker or a broken record (before it spawns), a ship dry-run that
  is blocked, a worktree held by another session, a fourth open session, a `main` merge conflict or a refused
  branch update, eval regressions or an eval run that fails, or an
  agent error, and ends at "ready:
  `/deliver <id>`"; it never ships, and never records `spec_accepted` or
  `live_checked` without the maintainer's yes; the `/auto` authorisation covers neither. A stop shows in `npm run sessions` as `auto · r<n> · <reason>`.
  A maintainer's `/drain` (or `/drain <id> …`) message is the same request for each intent whose `intent_accepted` is recorded and which is not merged at that message (narrowed to the ids the message names, if any): `auto_authorized` and `plan_approved`, that run only, recorded as `# <who>: "<the message>"`. An intent accepted later needs a new `/drain`. `/drain` (`.claude/skills/drain/SKILL.md`, coordinator only) runs `/auto`'s steps for every intent that can move, at most three runs and one heavy step at a time, and ends with `npm run inbox`: every stop that waits on a maintainer, with the words that move it. It leaves out an intent another person holds.
- An agent records a gate (`metadata.yml`) only on a maintainer's request in
  the current conversation, as `YYYY-MM-DDTHH:MMZ by-agent <handle>@<computer>`
  (the person is `npm run whoami`, never taken from a message); a subagent never
  does (`intents/README.md` → "Who edits what"). Old `YYYY-MM-DD` and
  `YYYY-MM-DD by-agent` values stay valid. Each intent has a `holder:` on
  `main`; `/spawn` and `/auto` refuse one another person holds (`npm run hold`).
- Merges into `main` are local. An agent merges, pushes, deletes a branch
  or removes a worktree only when a maintainer explicitly asks for that action
  in the current conversation, never on its own initiative, and only after
  the preconditions in `REVIEW-POLICY.md` → "Merging". Two exceptions. `/intent` reserves a new intent's number with
  `npm run reserve-id -- <id>` (a branch `intent/<id>` on `origin` holding
  only that draft), and asks the maintainer when that fails. And
  an agent may push the intent's own branch through `npm run push-branch -- <id>`
  (never forced, never `main`, never another branch, never a raw `git push`).
  Three callers push, nobody else: `npm run spawn` once the worktree exists; the
  coordinator after each commit it makes on an intent branch (`/auto`'s run
  start, round starts, `review.md`, stops and the ship stop; `/review`'s and
  `/live-check`'s commits; the end of `/konmari`); and the implementer after
  each `## Progress` commit and its `in-review` commit. The reviewer, live
  checker and KonMari agents push nothing. A `rejected` or `refused` push stops
  the caller; `origin not reached` and `skipped` (no remote named `origin`) do
  not.
- **Never `git checkout` a branch in the main checkout.** It belongs to the
  coordinator session. Implementers and reviewers work in their own
  worktrees.
- A change owes a **live check** when `REVIEW-POLICY.md` → "Live checks"
  says so. A fresh `product-advice-agent-live-checker` agent runs the steps
  (`/live-check <id>`, which `/auto` calls) and records evidence on a private
  page; a maintainer approves it. `live_checked: <stamp>` means "I read the
  live-check result, did the owner-only steps, and approve it", and is
  recorded, by that maintainer or by an agent on their request, before the
  merge. The agent's run is the check's evidence; the maintainer's approval
  is the gate.

## Parallel sessions

Several intents can run at once, each in its own worktree with its own
Claude Code session. One session, in the main checkout, is the
**coordinator**.

```
npm run spawn -- <id>           # worktree ../product-advice-agent-wt/<id>-<slug> on the intent's branch,
                                # npm run setup:worktree if defined, port 5200+(id mod 100), CLAUDE.local.md brief
npm run spawn -- <id> --remove  # after merge; refuses if unmerged, dirty or holding a link
npm run sessions                # every worktree: status, gates, ±main, dirty, session state
npm run sessions -- --log 30    # the raw event tail
```

- **State lives in three places, each with one owner.** Intent status and
  gates are in `metadata.yml` on the intent's branch; `npm run sessions`
  reads it from each worktree. Git facts (ahead/behind, uncommitted files)
  come from git. What each session is doing is in
  `.git/product-advice-agent-sessions.jsonl`, written by the hooks in
  `.claude/settings.json` on start, prompt, turn end, notification and end.
  That file is never committed, and no agent writes to it by hand. It holds
  **no prompt text**: a prompt is logged by its length, plus `skill` and `skillId` when it starts with one of this repo's slash commands (`/spec 17` logs `spec`, 17) and nothing else of it. Events are
  filed under the session's project directory, so a session that `cd`s into
  another worktree still shows as itself. A permission prompt or question
  shows as `needs you`. Claude Code's idle "waiting for your input"
  reminder shows as `idle`, but never hides a prompt still waiting on you:
  only your next prompt, the turn ending or the session ending clears it.
- **Branches are pushed while in progress.** An intent's own branch is on
  `origin` after spawn and after each coordinator write and implementer phase
  (`npm run push-branch -- <id>`, above). `npm run queue` and `npm run sessions`
  run `git fetch --prune origin` first (15 s cap; `--no-fetch` skips) and read
  `origin/<b>` beside the local branch: each intent shows its holder, `here` or
  `elsewhere`, and `unpushed`, `behind origin`, `diverged` or `stale`; the other
  computer's intents appear as `elsewhere` rows with no session detail. `/spawn`,
  `/auto` and `push-branch` refuse an intent held
  elsewhere (`npm run hold -- <id>` takes it over, through the branch).
  `npm run deliver` also deletes `origin/<b>`.
- **Only the coordinator** runs `/spawn`, `/sessions`, `/review`,
  `/live-check`, `/auto` and `/drain`, and sends "main moved, update" notices. A maintainer merges (or
  asks the coordinator to, per "Merging"), one branch at a time, running
  `npm run verify` on `main` after each merge.
- **A spawned session** works only on its branch and its intent. Its
  `CLAUDE.local.md` (gitignored, written by spawn) says which intent, branch
  and port it has. It never edits the queue (it is generated), never
  merges into `main`, and sets `status: in-review` when done.
- **`/spawn` launches the implementer itself** when `metadata.yml` already
  records the gate the type needs (`plan_approved` for feature/fix/refactor,
  `intent_accepted` for adjustment/experiment): a background
  `product-advice-agent-implementer` agent working in the worktree. With a gate missing
  it hands over instead. On completion the coordinator reports and offers
  `/review`; outside an `/auto <id>` run (`.claude/skills/auto/SKILL.md`) it
  never runs it unprompted, and it never records a gate or merges.
- **A launched implementer is not a session in `npm run sessions`.** Hooks
  run per session and file events under `CLAUDE_PROJECT_DIR`, so the
  implementer files none under the worktree (its row shows `no events`) and
  the coordinator's row reflects only the coordinator's own session.
  Progress shows in the worktree's `status`, `dirty` and `ahead` columns
  (the implementer commits early), and `in-review` means it finished.
- Who the maintainers are is `maintainers.yml`; this clone's person is
  `npm run whoami`. Keep it to about three intent sessions (or launched implementers) at
  once. Merges and reviews are serial, so more sessions mostly add updates.
- Spawned worktrees live outside the repo on purpose, so the project's
  tools never pick up a nested checkout. Each worktree installs its own
  dependencies: `npm run setup:worktree` (`uv sync --frozen`), which spawn
  runs.

## Architecture

The principles, how each is checked and the recorded exceptions are in
`docs/architecture.md`; this section is the module map.

Python package `advisor` in `src/advisor/`, tests in `tests/`, local
Langfuse stack in `infra/langfuse/`.

**Pure, tested logic** (the `CORE_CODE` modules in
`scripts/intent-check-lib.mjs`):

- `catalogue.py`: `Product`, `load_catalogue` (validates, names product and
  field), `search_products` (AND of the category, price and stock filters; any keyword
  matches; order by distinct keywords matched, then price, then id; limit
  clamped to 1..10; keywords case-insensitive, spaces and hyphens ignored via `fold`, the one fold the search, `keywords_matched`, the case checks and `_call_satisfies` share; `_norm` stays for `misnamed` (§32)). The agent's tool, not
  `search_products`, falls back to the filters alone when no row matches a keyword and adds
  `keywords_matched` to each row of a keyword search (§22 B11). It also appends, after the filter rows and outside `limit`, a product whose whole name (folded) is a keyword but that the filters drop, with `filters_failed` listing the filters it fails (§30; `named_products`, `failed_filters`). Data: `data/catalogue.json`, synthetic.
  `catalogue_build.py` is the seeded generator behind the 500 products (the first 32
  are hand-written); `build_products` is pure and not imported at runtime (not in
  `CORE_CODE`; its `main` reads and writes the file, so it is I/O); `python -m advisor.catalogue_build`
  rewrites the file, `--check` compares (a test pins the file to a rebuild).
- `amounts.py`: `stated_amounts` and `unstated_price_filters` (§33): the
  `max_price` / `min_price` of a `search_products` call that the question does
  not contain as a number (digits, within 1; `min_price` 0 passes). Pure.
- `agent.py`: `run_agent` (the tool loop, at most 5 model turns, error tool
  results for bad calls, fixed fallback answer; asks once to search when the
  model answers in text before any `search_products` call, §31; the search
  tool appends the named product the filters drop, with `filters_failed`, §30;
  `_execute`
  drops the price filters `amounts.py` reports and wraps the result as
  `{ignored_filters, note, results}`, the tracer's arguments gaining
  `not_applied`, §33) and `answer_question` (input
  guardrail, agent, output guardrail, one trace). Pure orchestration over a
  `ModelClient` and tool functions.
- `guardrails.py`: `check_input` / `check_output`, the seam (both allow in
  the skeleton); a block gives the fixed refusal.
- `models/`: the `ModelClient` protocol and message types (`base.py`), the
  scripted fake for tests and evals (`fake.py`), and `make_client` with the
  provider registry. `models/anthropic_model.py` is the Anthropic adapter and
  `models/ollama_model.py` the Ollama adapter (the local default, keyless,
  over `/api/chat` with `httpx`, imported only there). `complete` takes an
  optional keyword-only `schema` (a JSON Schema the reply must fit): the
  Anthropic adapter sends it as `output_config.format` and, with a schema
  only, turns a `refusal` or `max_tokens` stop into `ModelError`; the Ollama
  adapter refuses it with `ModelError`; the agent never passes one.

**Offline evals** (`src/advisor/evals/`, console script `advisor-eval`):
`cases.py` (the case model and file validation) and `score.py` (the
deterministic checks) are pure and core code (in `CORE_CODE`); `run.py` is the I/O (case file, client,
clock, stdout, the JSON report in `evals/runs/`) with its own recording
tracer. It loads `advisor.tracing` only when the three `LANGFUSE_*` variables are set (it then traces each case, tagged `eval`), and imports no provider SDK. Cases are
data in `evals/cases.jsonl`.
`cases.catalogue_problems` checks the cases against the catalogue (a test in
`verify` runs it on the committed file; rules in `docs/decisions/0003-catalogue-changes.md`),
and the run report records `catalogue_sha256` beside the cases and prompt hashes.

**Error analysis** (`advisor-analysis`, §9 and §10, same package). Pure: `coverage.py`
(the question grid and the catalogue check), `labels.py`, `taxonomy.py`,
`counts.py`, `report.py`, `modeljson.py`, `annotate.py` (§10: the `Annotations`
protocol for Langfuse annotation queues and the judge score, case selection, trace matching and
label building; SDK-free), `generate.py` (prompt and filter
over a `ModelClient` it is given), and `dimensions` in `cases.py`. I/O:
`analysis.py` (the subcommands `generate`, `view`, `taxonomy`, `counts`,
`queue` and `import`, files, clock, exit codes; it imports `advisor.tracing`
only inside `queue`, `import` and `judge`) and `view.py`,
the local FastHTML label viewer; `view.py` and `chat.py` are the only modules that
import `fasthtml`, `starlette` or `uvicorn` (`tests/test_boundaries.py`); both bind
127.0.0.1 only. The prompts for `generate` and `taxonomy` are `src/advisor/evals/prompts/*.md`.
`run.py` also records turns, tool results and guardrail checks per case.
Committed data: `evals/cases.jsonl` (the 50 cases, §15), `evals/labels/*.jsonl`,
`evals/taxonomy.json` (format in README.md "Error analysis"). `evals/generated.jsonl`
is a generated pool, not committed (the 35 new cases were rewritten from it).

**Eval runs on changes** (§17): `evals/baseline.py` is pure (`EVAL_PATHS` and `owes_run`, the baseline
and `compare`); `analysis.py` adds `baseline`, `compare`, `owes-run` and `hashes` (files and git, no model).
A report's content hashes read CRLF as LF (`content_sha256`, `hash_form: "lf"`, §29).
`REVIEW-POLICY.md` -> "Eval runs" is the rule, the skills the procedure.

**Paired statistics** (§39): `evals/paired.py` is pure (the exact sign test in
integers, Wilson, per-case rates, pairing and the section texts; not in `CORE_CODE`, tested
like core) and `evals/paired_command.py` is its I/O (reports, judgements, validation files;
no model). `baseline.source_warnings` is the one place `compare` and `paired` build the
"differs" warnings. `evals/pairwise.py` is pure (pair text, `PAIR_SCHEMA`, `parse_pair`, the
both-order `outcome`, case selection, the pair label line, `pair_agreement` and
`validation_markdown`; not in `CORE_CODE`) and `evals/pairwise_judging.py` is its I/O
(`judge-pair`, `judge-pair-validate`; Anthropic only through `judging._client`); the
`view-pairs` page is `make_pairs_app` in `view.py`, still the only FastHTML importer. The prompt
is `src/advisor/evals/prompts/judge-pair.md`; committed data goes under `evals/pairwise/`
(`<a>__<b>.jsonl`, `labels/`, `validation.md`).

**Shared protocol** (neither core nor I/O): `tracer.py` holds the `Tracer`
protocol and the no-op, SDK-free and without I/O, so the pure modules
import it.

**Conversations** (§37): `conversation.py` is pure core (`Turn`, the 6-turn window,
`customer_text`, the in-memory `ConversationStore` of at most 20); `run_agent` and
`answer_question` take `history=()`. `chat.py` is I/O: the one-page FastHTML chat
and `advisor-chat`, one trace per turn tagged `chat`, `conversation:<id>`, `turn:<n>`.

**I/O and wiring** (not core; the live check covers them): `cli.py` (entry
point, exit codes), `chat.py` (the chat entry point, above), `config.py` (environment and `.env`), `tracing.py` (the
Langfuse tracer, `SafeTracer`, `make_tracer`, and `LangfuseAnnotations` /
`make_annotations`, the only code that calls Langfuse's queue, score-config,
score and observation APIs; a tool observation carries the rows the tool returned; it re-exports `Tracer` and
`NoopTracer` from `tracer.py`), `prompts/system.md` (the shipped prompt).

**LLM judge** (§16, `advisor-analysis judge` / `judge-validate`): `evals/judge.py`
is pure (scope, conversation text, prompt, verdict parsing, split rules,
agreement maths, `validation.md`; not in `CORE_CODE`, tested like core) and
`evals/judging.py` is its I/O (files, the Anthropic-only `ModelClient`, the
key check, `Annotations`). The score `judge-no-fit` is written by
`LangfuseAnnotations.write_scores` in `tracing.py` with a deterministic id,
never in a queue and never named `pass`. Committed data: `evals/judge/split.json`,
`evals/judge/validation.md`, `evals/judgements/*.jsonl`. The prompt is
`src/advisor/evals/prompts/judge-no-fit.md`. Every judge call passes
`judge.VERDICT_SCHEMA`, and `parse_verdict` reads the reply strictly with
`json.loads`; `extract_json` serves `generate` and `taxonomy` only.

**Conventions worth knowing before editing**

- Provider and tracing libraries are imported in exactly one module each:
  `anthropic` only in `models/anthropic_model.py`, `httpx` only in
  `models/ollama_model.py`, `langfuse` only in
  `tracing.py` (`tests/test_boundaries.py` enforces it). The agent and CLI
  see the `ModelClient` and `Tracer` protocols only. The pure modules load
  neither `langfuse` nor `opentelemetry` (a subprocess test in
  `tests/test_boundaries.py` enforces it).
- The CLI speaks to the user through `print` only. Library log lines that
  propagate to the root logger (e.g. OpenTelemetry's "Failed to export span
  batch") reach stderr only with `--debug`; without it,
  `cli._configure_logging` gives the root logger a `NullHandler` unless
  logging is already set up. `tests/test_cli_stderr.py` proves the cases.
  One known exception: importing `langfuse` attaches its own stderr handler
  to the `httpx` logger at WARNING, so an `httpx` warning can still show.
- Tracing never changes a run: every Langfuse call is wrapped and swallowed,
  flush waits at most 5 s, and tracing is a no-op unless `LANGFUSE_HOST`,
  `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are all set.
- Provider SDK clients are built with their own tracing off (the Anthropic
  adapter passes `open_telemetry=False`), so a run is one Langfuse trace.
- Tests drive a scripted fake `ModelClient` and assert on what it received.
  `tests/conftest.py` makes any socket connect fail the test. Never build
  the real adapter or Langfuse client in a test without patching it.
- `mypy --strict` covers `src/advisor`; ruff lints and formats everything.
- Secrets live in `.env` and `infra/langfuse/.env` (both gitignored); only
  `.env.example` files with placeholders are committed.
- A new provider is a new `models/<provider>.py`, a name in `KNOWN_PROVIDERS`
  and a branch in `make_client`, and its own tests. A provider that needs a
  key also gets a line in `PROVIDER_KEY_ENV`; a keyless one (ollama) has none,
  and the CLI then skips the key check and passes no key.

**Live checks (`REVIEW-POLICY.md` → "Live checks", rule 1)** are owed for
changes to `src/advisor/cli.py`, `src/advisor/chat.py`, `src/advisor/models/`,
`src/advisor/tracing.py`, `src/advisor/prompts/` and `infra/`.

**Reviewed tier by meaning**: `src/advisor/prompts/**`,
`src/advisor/guardrails.py`, `src/advisor/cli.py`, `src/advisor/chat.py`, `src/advisor/config.py`,
`.env.example` files, `src/advisor/tracing.py`.

## Conventions that already apply

- Model calls and external APIs are faked or recorded in tests, never called
  live from the suite.
- No secret, token or real user data is committed, including in fixtures
  and logs.
- No new dependency arrives without a line in the intent's `plan.md` saying
  why.
