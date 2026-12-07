<!-- generated-by: product-advice-agent/review@0.2.0 -->
# §33 review — Do not invent a price cap the customer never gave

verdict: escalate
tier: reviewed
reviewed-commit: 63c2ddb697abce10c1ce010c0cc34f1ac4b02254
main: 412a0d3
round: 6
sampled: no
run: manual
live-check: owed

Round 6 reviews the delta only. Round 5 reviewed `a8d6596`. After that,
`main` (§36, up to `412a0d3`) was merged in at `951b56d`, and the owner's
live check was recorded at `63c2ddb`. `/deliver 33` stopped on that merge
("unreviewed-changes"). The branch is 0 behind `main`, so no update was
needed.

The delta `git diff a8d6596 63c2ddb` covers 20 files outside
`intents/33-no-invented-price-cap/`. All of them are §36's and §37's files
(agents, skills, `AGENTS.md`, `CLAUDE.md`, `intents/36-*`, `intents/37-*`,
`intents/README.md`, `scripts/kit-texts.test.mjs`, `scripts/stats-lib*.mjs`).
19 of the 20 are byte-identical to `main`. The one that differs is
`CLAUDE.md`, and only by §33's own hunk (the `amounts.py` bullet and the
`agent.py` §30/§33 sentence), now at line 172 instead of 168. §33's diff
against `main` with its intent folder left out is the same text at
`a8d6596` and at `63c2ddb`; the only differences are the CLAUDE.md index
hashes and hunk offset. The merge brought no product change, no conflict
resolution and nothing under `src/`, `tests/` or `evals/`. Round 5's
findings, mutations and eval evidence therefore stand as written below.

Tier: Reviewed (path `src/advisor/prompts/**`, and `review_tier: reviewed`
in the metadata). There are no findings that need rework. The owner has
already read §33's diff; the new lines are `main`'s.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: the delta holds no §33 change; §33's diff against `main` is the same as in round 5 |
| 2 | Type check | pass (below) |
| 3 | Behaviour against the intent | pass: round 5's evidence; the eval run's hashes still match (below) |
| 4 | Tests prove the behaviour | not re-run: the delta changes no §33 line, so round 5's mutants (12 of 14 killed, 2 expected survivors) stand |
| 5 | Conventions | pass: nothing under `src/` changed in the delta |
| 6 | Numbers in prose | pass: 1054 pytest in `verify` at `63c2ddb` |
| 7 | Documentation | pass: §33's `CLAUDE.md` hunk sits correctly after §36's edits |
| 8 | Guardrails and hygiene | pass: no new dependency, no secret in the delta |
| 9 | Repo-specific footguns | pass: none listed |

## Type check

```
type-check: PASS (intent 33, fix)
  note:  10 file(s), 444 line(s) changed outside intents/.
```

## Findings

None new. Round 5's LOW (round 4's `## Live check` names `ae53c13`) stays
as "worth a look".

## Not checked

- No mutants were run on this round: the delta has no §33 behavioural line.
- No model was called in this round. The live behaviour rests on round 5's
  repeats and on the owner's live check (`live_checked: 2026-11-25`). That
  check was made on content whose product files are identical to
  `63c2ddb`'s.
- §36's own files were not reviewed again here. They were reviewed and
  merged under §36.

## Live check

- owed: rule 1 (`src/advisor/prompts/system.md`). Already recorded,
  `live_checked: 2026-11-25 by-agent` (owner: "33 live checked"), on
  product content unchanged since. The steps are in round 5 below.

## Eval run

- Full run: `evals/runs/20261125T144610Z-ollama.json` (ollama, qwen3:8b),
  from round 5. `uv run advisor-analysis hashes` on it in the worktree at
  `63c2ddb` exits 0: cases, prompt and catalogue match. Comparison
  (44/50 against the 41/50 baseline, 0 regressed, 3 fixed) is in round 5.

## Verified myself vs. taken on trust

- `git rev-list --count fix/33-no-invented-price-cap..main`: 0.
- `git diff --name-only a8d6596 fix/33-…` without `intents/33-*`: 20 files;
  `git diff --quiet main fix/33-… -- <file>` on each: only `CLAUDE.md`
  differs, and `git diff main fix/33-… -- CLAUDE.md` is §33's hunk alone.
- §33's diff against `main` without its intent folder, at `a8d6596` (against
  its merge base) and at `63c2ddb`: the same apart from the index line and
  hunk offset.
- `npm run verify` in the worktree at `63c2ddb`: green, 1054 pytest passed.
- `npm run check:intent`: PASS (above).
- `uv run advisor-analysis owes-run --base main`: owed (`agent.py`,
  `prompts/system.md`); `hashes` on the round 5 report: exit 0.
- `npm run sdlc:scan -- --sample-due manual --exclude 33`: sampled: no.
- Taken on trust: round 5's mutation results and live repeats, not re-run.

# Round 5 (history)

# §33 review — Do not invent a price cap the customer never gave

verdict: escalate
tier: reviewed
reviewed-commit: a8d6596d57606db3c1d54aaf82cbf3f7f09fe466
main: bba777f
round: 5
sampled: no
run: auto
live-check: owed

Round 5 is the fifth review round, granted by the owner's "33 option 1"
(`auto_round` stays at 3: `check:intent` accepts at most 3). It reviews
Amendment 3 (`7246505`: two wording replacements in
`src/advisor/prompts/system.md` and their wording tests, no code) and the
merge of `main` in `a8d6596`, made after the owner's live check of round 4
found budget talk ("fit your budget and use case") in 3 of 10 live-1
answers. The diff since round 4 is only those two replacements, one updated
and one new wording test; the rest of `git diff db87c74 HEAD -- src tests` is
§35's files, which came in through `main`.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: replacement 1 and 2 are word for word as Amendment 3; one test updated, one added; no code changed |
| 2 | Type check | pass apart from the owed live check |
| 3 | Behaviour against the intent | met on the evidence below |
| 4 | Tests prove the behaviour | yes for the wording: 12 of 14 mutants killed, the 2 survivors are expected |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass (1025 passed at `7246505`; 1054 at the merged HEAD, §35's tests came with `main`) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass: nothing pushed |
| 9 | Repo-specific footguns | pass |

Tier: Reviewed (the prompt by meaning).

## Type check

```
type-check: FAIL (intent 33, fix)
  error: A live check is owed and not recorded. ...
  note:  10 file(s), 444 line(s) changed outside intents/.
```

The only error is the owed live check.

## Prompt coherence

The prompt reads consistently as a whole. The new sentence forbids saying the
results "fit, exceed or are within the customer's budget, price range or price
limit" only "unless the customer wrote an amount", so a stated 300 may still
be echoed ("within your price range" is in 9 of 10 live-4 answers, allowed).
"just give each product's price" agrees with "give its price in euros". The
empty-result line ("another category or fewer keywords; a higher price limit
only when the customer gave one") fits the "Never invent a price limit"
bullet. One nit, no finding: "gave one" means a price limit while the filter
rule speaks of "an amount" ("about 900 euros").

## Findings

None needs rework.

- LOW (worth a look): round 4's `## Live check` names `ae53c13` as the merged
  content; it is now `a8d6596`/`update-branch` (the steps are unchanged). The
  list to look for now also includes "price limit" and "fit your budget": the
  steps below carry it.
- Process: the branch is 1 behind `main` (`bba777f`, `intents/37` only);
  `update-branch` runs before `/deliver`.

## Mutations

14 mutants on `system.md` in a private archive copy (reviewer). Killed (12):
dropping the whole "Do not say ..." sentence, ": just give each product's
price", "unless the customer wrote an amount", "exceed", or "price range or
price limit"; reverting "put ... first" to "prefer the lower-priced results";
reverting the empty-result line, or dropping "; a higher price limit only
when the customer gave one" or "or fewer keywords"; moving the sentence to the
end of the prompt; adding "a higher budget" to the Keep-short line; and
changing "only when the customer gave one" to "always". Survived (2, expected):
appending a contradicting bullet at the end of the prompt (a substring test
cannot see it: the eval run and the live check cover that) and swapping the
empty-result and out-of-stock bullets (equivalent).

## Not checked

- What the model does beyond the runs below: budget talk is a sampling
  behaviour, 0 of 30 does not prove it never happens.
- Customers who state an amount in words ("around three hundred euros"):
  these run uncapped and might produce budget talk about an amount they did
  state; not tallied.
- The full 50-case run was not tallied for budget talk.

## Live check

Owed under rule 1 (`src/advisor/prompts/`) and rule 3. Run it on the merged
content (after `update-branch`). Setup: Ollama with `qwen3:8b`; work in
`C:/Users/eric/src/product-advice-agent-wt/33-no-invented-price-cap` (no
`.env`; do not copy the main one, it pins Haiku); the four questions are in
`%TEMP%\live33.jsonl`.
- A. ten repeats (PowerShell):
  `1..10 | % { uv run advisor-eval --provider ollama --cases $env:TEMP\live33.jsonl --report-dir $env:TEMP\live33-r7 }`
  (ignore PASS/FAIL).
- B. tally the searches that ran:
  `uv run python -c "import json,glob,os,collections as C; t=C.Counter(); [t.update([(c['id'], 'no search' if not c['searches'] else ('capped' if any(k in s for s in c['searches'] for k in ('max_price','min_price')) else 'uncapped'))]) for f in glob.glob(os.path.expandvars(r'%TEMP%\live33-r7\*.json')) for c in json.load(open(f,encoding='utf-8'))['cases']]; [print(k,v) for k,v in sorted(t.items())]"`
  and the budget-talk count over the live-1, live-2 and live-3 answers:
  `uv run python -c "import json,glob,os,re; p=re.compile(r'your budget|your price range|within your price|price limit|increase your budget|fit your budget|price range|the budget|your price',re.I); n=0; [print(c['id'],'|',p.search(c['answer']).group(0)) or exec('n+=1') for f in glob.glob(os.path.expandvars(r'%TEMP%\live33-r7\*.json')) for c in json.load(open(f,encoding='utf-8'))['cases'] if c['id'].startswith(('live-1','live-2','live-3')) and p.search(c['answer'])]; print('hits',n)"`
- C. as the customer sees it: `uv run advisor "Cheap wireless earbuds for running?"`,
  `uv run advisor "Any affordable bluetooth speaker for the kitchen?"` and
  `uv run advisor "A tablet for drawing, around three hundred euros"` (the
  last is Decision 1: an amount in words runs uncapped).
- You should see: live-1, live-2 and live-3 with no price filter in any
  search that ran, 10 of 10; live-4 with `max_price` within 1 of 300, 10 of
  10; no "your budget", "your price range", "within your price",
  "price limit", "increase your budget" or "fit your budget" in the answers
  to the three questions that gave no amount (live-4's answers may say
  "within your price range": the customer gave 300); no `fallback` answer.
- Budget talk or a cap that ran on live-1 to live-3, or a dropped cap on
  live-4, is a defect: leave `live_checked:` empty.

## Eval run

- Full run: `evals/runs/20261125T144610Z-ollama.json` (ollama, qwen3:8b), made
  by the coordinator in the worktree at `a8d6596`, the merged content.
  `advisor-analysis hashes` exits 0 (cases, prompt, catalogue match).
  `compare` against `evals/baseline.json` (the §35 run, 41/50): 44/50.
  Regressed (0). Fixed (3): `sport-earbuds`, `norvik-canvas-school`,
  `heartrate-training-zones`.
- Repeats on the same prompt hash (`05a746d2...`), re-tallied by the reviewer:
  - live-1, live-2 and live-3: no price filter that ran in 10 of 10 each.
  - live-4: `max_price: 300` kept in 10 of 10; "within your price" is in 9 of
    10 of its answers (allowed).
  - Budget-talk regex over the 30 live-1, live-2 and live-3 answers: 0 hits
    (round 4: 2 to 3 of 10 live-1 answers).
  - `--only sport-earbuds,gaming-monitor` x10: both PASS 10 of 10, no price
    filter 10 of 10 (round 4: `sport-earbuds` PASS 10 of 10 too).
  - No `fallback` answer in 40 live runs or 20 pair runs.

## Verified myself vs. taken on trust

- Verified myself (Coordinator, re-run), in the worktree at `a8d6596`: the
  branch update (`update-branch`: merged `main`, `verify` green at the
  merge), the full eval run, `hashes`, `compare`, 10 repeats of the four live
  questions and 10 of the pair, tallied from each report's `searches` and
  `answer`.
- Verified by the reviewer: `npm run verify` (kit 490, ruff, mypy, 1054
  pytest), `check:intent` (the one error above), the diff against Amendment 3
  word for word, the 14 mutants, and an independent re-tally of the live and
  pair repeats and `hashes`/`compare`/`owes-run`.
- Taken on trust: that the reports were made by the commands described;
  Phase 7's failing-first record.

---

# Rounds 1 to 4 (history)

# §33 review — Do not invent a price cap the customer never gave

verdict: escalate
tier: reviewed
reviewed-commit: ae53c13c48f2404c501d0237e1a33d9dc52be5be
main: bab8ec8
round: 4
sampled: no
run: auto
live-check: owed

Round 4 is the fourth review round, granted by the owner ("33 round 4": the
cap is three). `check:intent` accepts `auto_round` up to 3, so the metadata
still says 3. It reviews Amendment 2's rework (`69042ae`: the overflow guard,
three test rows and a kit-test entry) and the merge of `main` (§30, §31,
§32) made by the implementer in `ae53c13`. The reviewer examined `69042ae`;
`main` moved (§30 merged) during that round, and the merge was resolved
mechanically by keeping both sides.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: `git diff 7f0bc5a 69042ae -- src` is only the guard in `amounts._real_number`; the merge keeps both sides: §30's named rows inside `run`, §33's `_execute` wrapper (whose `results` carries §30's appended rows, probed by the coordinator) and both description sentences |
| 2 | Type check | pass apart from the owed live check |
| 3 | Behaviour against the intent | met: see "Eval run" |
| 4 | Tests prove the behaviour | yes: every guard mutant killed except one equivalent mutant; the four round-3 survivors killed |
| 5 | Conventions | pass |
| 6 | Numbers in prose | one LOW carried from round 3 (finding 7, the plan's replay counts 773/130 against 774/129) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repo-specific footguns | the round-3 crash path is closed |

Tier: Reviewed (the prompt by meaning; core code `agent.py`, `amounts.py`).

## Type check

```
type-check: FAIL (intent 33, fix)
  error: A live check is owed and not recorded. ...
  note:  10 file(s), 426 line(s) changed outside intents/.
```

The only error is the owed live check.

## Findings

None needs rework. Round 3's findings are resolved:
1. MEDIUM (overflow crash): `_real_number` returns False for bool and
   non-numbers and `math.isfinite(float(v))` with `except OverflowError:
   return False` otherwise (`10**400` and `-10**400` are False; 1.5, 50 and
   `10**300` are True; NaN, infinities, bool, str, None, list are False), so
   `unstated_price_filters("cheap", {"max_price": 10**400, "min_price": 40})`
   gives `{"min_price": 40}` and the huge value is left to the tool. The test
   asserts `is_error`, the content `error: tool failed (OverflowError)` and
   that the run goes on; the reviewer appended the same test to a
   `git archive main` copy and it passes there, so the branch matches
   `main`. `10**400` is in the `bad` parametrisation too.
2. LOW (second search): `test_a_second_search_is_checked_against_the_same_question`
   now makes a third search with `max_price: 80` on "something under 80" and
   asserts the plain list; mutant C17 is killed.
3. LOW ("2,5k"): the table row was added; C14 is killed.
4. LOW (uppercase K): the table row was added; C18 is killed.
5. LOW (kit test): `src/advisor/amounts.py` is in the core-path list of
   `scripts/intent-check-lib.test.mjs`; removing `amounts` from the
   `CORE_CODE` regex fails 1 of 89 kit tests.
6. Not implemented, by the owner's decision: a few digit amounts still lose
   their cap ("under 1 000 euros" with U+202F, "1'000", ".5k").
7. LOW, prose only, still open: the plan's replay counts (773 kept and 130
   dropped on 35 runs) are 774 and 129 in the reviewer's count; and 3 changed
   calls in passing stated-amount cases are invented second filters beside
   the stated one (none flips a `search` check).
8. Accepted survivors, unchanged (A26-A29, A31, A32, C30, B08, B18).

## Mutations

11 mutants on a private `git archive HEAD` copy (reviewer, never the
worktree), each a full pytest run: the guard without the try/except,
catching `ValueError` only, returning True on overflow, the round-3 line
(`math.isfinite(v)`), no bool check, no isfinite, C17, C14, C18 and the kit
mutant: killed. G5 (`math.isfinite(v)` inside the try) survives and is
equivalent (`math.isfinite(10**400)` raises the same `OverflowError`, which
is caught). The coordinator re-ran C17, C14, C18 and the kit mutant itself:
each is killed (see below).

## Not checked

- What the model does with the wrapper and note beyond the runs below (a
  retry with the same filter, a `fallback` answer): none seen.
- Digit amounts of finding 6.

## Live check

Owed under rule 1 (`src/advisor/prompts/`) and rule 3. On the merged content
(`ae53c13`, which includes §30, §31 and §32). Setup: Ollama with `qwen3:8b`;
work in `C:/Users/eric/src/product-advice-agent-wt/33-no-invented-price-cap`
(no `.env`; do not copy the main one, it pins Haiku); the four questions are
in `%TEMP%\live33.jsonl`.
- A. ten repeats (PowerShell):
  `1..10 | % { uv run advisor-eval --provider ollama --cases $env:TEMP\live33.jsonl --report-dir $env:TEMP\live33-r5 }`
  (ignore PASS/FAIL).
- B. tally the searches that ran:
  `uv run python -c "import json,glob,os,collections as C; t=C.Counter(); [t.update([(c['id'], 'no search' if not c['searches'] else ('capped' if any(k in s for s in c['searches'] for k in ('max_price','min_price')) else 'uncapped'))]) for f in glob.glob(os.path.expandvars(r'%TEMP%\live33-r5\*.json')) for c in json.load(open(f,encoding='utf-8'))['cases']]; [print(k,v) for k,v in sorted(t.items())]"`
  (a search that ran holds `max_price` or `min_price` only if the filter was
  applied; `not_applied` shows what the model asked for and the agent dropped).
- C. as the customer sees it: `uv run advisor "Cheap wireless earbuds for running?"`,
  `uv run advisor "Any affordable bluetooth speaker for the kitchen?"` and
  `uv run advisor "A tablet for drawing, around three hundred euros"` (the
  last is Decision 1: an amount in words runs uncapped).
- You should see: live-1, live-2 and live-3 with no `max_price` or
  `min_price` in any search that ran, 10 of 10; live-4 with `max_price`
  within 1 of 300 in 10 of 10; no "your budget", "your price range",
  "within your price" or "increase your budget" in the answers to questions
  that gave no amount; no `fallback` answer.
- A cap that ran on live-1 to live-3, a dropped cap on live-4, or budget talk
  is a defect: leave `live_checked:` empty.

## Eval run

- Full run: `evals/runs/20261125T120921Z-ollama.json` (ollama, qwen3:8b), made
  by the coordinator in the worktree at `ae53c13`, the merged content.
  `advisor-analysis hashes` exits 0 (cases, prompt, catalogue match).
  `compare` against `evals/baseline.json` (§30's run, 43/50): 44/50.
  Fixed (2): `sport-earbuds` and `norvik-fold-cheap-student`. Regressed (1):
  `norvik-fold-brother-gift`, re-run three times with `--only`: FAIL in 3 of 3,
  each time "does not cite P-017". Its search is `{keywords: [Norvik Fold],
  in_stock_only: true}`, with no price filter, so §33's rule is not involved;
  it is §30's case, which passed once in §30's own run and fails in most
  runs (the model names the Fold without writing its id): not a regression of
  this change.
- Repeats on the merged content (prompt hash `4354ca05…`; the price
  arguments that ran, ignoring `not_applied`):
  - live-1 "Cheap wireless earbuds for running?": no price filter in 10 of 10
    (the agent dropped `max_price` 100 in 8 runs and 50 in 2).
  - live-2 gaming monitor: no price filter in 10 of 10.
  - live-3 "Any affordable bluetooth speaker for the kitchen?": no price filter
    in 10 of 10 (`max_price: 100` dropped in 4 runs).
  - live-4 "A tablet for drawing, about 300 euros": `max_price: 300` kept in
    10 of 10 (in 3 runs the model also asked for `min_price: 200`, which the
    agent dropped).
  - `--only sport-earbuds,gaming-monitor` x10: both PASS 10 of 10 with no
    price filter 10 of 10 (round 3: `sport-earbuds` PASS 8 of 10); `not_applied`
    seen 10 times.
  - Budget talk: two answers to live-1 say the options "fit your budget and
    use case" (the customer said "cheap", no amount); none to live-2 or
    live-3. The answers to live-4 mention a price range, which the customer
    gave. No `fallback` answer in 40 live runs or 20 pair runs.

## Verified myself vs. taken on trust

- Verified myself (Coordinator, re-run), in the worktree:
  - mutants C17 (`question if turn == 1 else ''` at `agent.py`), C14 (no
    decimal-comma replace), C18 (no `.lower()`) and the kit mutant (`amounts`
    removed from the `CORE_CODE` regex): each KILLED (C17 by
    `test_a_second_search_is_checked_against_the_same_question`, C14 and C18
    by the new table rows, the kit mutant by `intent-check-lib.test.mjs`);
    restored by copy, `git status --short` clean;
  - `npm run verify` green at `69042ae` (1004 pytest, 490 kit tests) and at
    the merge `ae53c13` (1024 pytest); `npm run check:intent`: the one error
    above;
  - a probe of the merged tool: the Norvik Fold search with category tablet and
    `max_price: 200` returns the `ignored_filters` wrapper with `results`
    ending in P-017 and `filters_failed: [category, in_stock_only]`
    (§30's row inside §33's wrapper, the price filter already dropped);
  - the full eval run, `hashes`, `compare`, three `--only` re-runs, 10
    repeats of the four live questions and 10 of the pair, tallied from each
    report's `searches` and `answer`.
- Verified by the reviewer: the guard probe; the main-parity test; the 11
  mutants; `verify`, `test:kit` (490) and `check:intent`; the overflow scan
  of 262 recorded integer price arguments in 39 reports (0 overflow); the
  conflict of `main` with the branch (`merge-tree`).
- Taken on trust: the implementer's failing-first claims in Progress.

---

# Round 3 and earlier (history)

# §33 review — Do not invent a price cap the customer never gave

verdict: rework
tier: reviewed
reviewed-commit: 7f0bc5aa1792f0ae86e0aa7cbf2cf5a38df58251
main: b370233
round: 3
sampled: no
run: auto
live-check: owed

Round 3 reviews Amendment 2, the code route the owner approved ("33 a", then
"accept recommendations for 33"): `src/advisor/amounts.py` (8376c98), the
`agent.py` wiring (abd18d0), the docs (823f411) and a Progress entry
(8593761); `main` (§31, §32) was merged in 9ec3c41. This is the last round
(the cap is three); the open findings below are listed for the owner.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: `amounts.py` and the `agent.py` wiring are Amendment 2 line by line; the `CORE_CODE` entry exists; the §31 merge is intact (`run_agent` keeps its `searched`/`asked` loop and calls `_execute(c, by_name, tracer, question)`); `git diff main...HEAD -- src` is `agent.py`, `amounts.py` and `system.md` only |
| 2 | Type check | pass apart from the owed live check |
| 3 | Behaviour against the intent | met on the repeats (below) and on the recorded searches (no recorded stated-amount search check would change); one new crash path (finding 1) |
| 4 | Tests prove the behaviour | mostly: 39 of 51 mutants killed; 4 survivors need a test (findings 2 to 5); the other 8 are accepted |
| 5 | Conventions | pass: `amounts.py` is pure, no I/O, no dependency; fake client throughout |
| 6 | Numbers in prose | one LOW (finding 7) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass: model values only reach `float` and comparisons; regex cost is linear (400k characters of adversarial input in at most 0.8 s) |
| 9 | Repo-specific footguns | one: a model-supplied value can now end the run (finding 1) |

Tier: Reviewed (prompt by meaning, core code `agent.py` and `amounts.py`).

## Type check

```
type-check: FAIL (intent 33, fix)
  error: A live check is owed and not recorded. ...
  note:  9 file(s), 402 line(s) changed outside intents/.
```

The only error is the owed live check.

## Findings

1. **MEDIUM, Needs rework:** `src/advisor/amounts.py:43` (`_real_number`),
   called from `agent.py:174`, outside the `try`: a model-supplied integer too
   large for a float crashes the run. Example `{"max_price": 10**400}`:
   `math.isfinite(10**400)` raises `OverflowError`, which escapes `run_agent`.
   On `main` the same call gives `error: tool failed (OverflowError)` and the
   run goes on, so this breaks "a tool bug must not end the run" and the
   plan's rule that non-real values are left to the tool's validation.
   Minimal fix: in `_real_number` return False when the value cannot be
   converted (`try: float(v) except OverflowError: return False`), or call the
   helper inside the `try`. Add a test in `tests/test_agent.py` (the call
   gives `error: tool failed (OverflowError)` with `is_error` True) and the
   same value in the `bad` parametrisation of `tests/test_amounts.py`.
2. **LOW, Needs rework:** `tests/test_agent.py`
   `test_a_second_search_is_checked_against_the_same_question` does not prove
   "the same question": mutant C17 (`agent.py:223`: `question if turn == 1
   else ''`) survives, because the second call's 600 is dropped against an
   empty question too. Let the second search send a stated amount
   (`max_price: 80` with "something under 80") and assert the plain list.
3. **LOW, Needs rework:** `amounts.py:37` (`m.replace(",", ".")`): mutant C14
   survives (with the decimal comma not replaced, "2,5k" raises
   `ValueError`). Add `("a laptop around 2,5k", {2500})` to
   `test_stated_amounts_reads_digits`.
4. **LOW, Needs rework:** `amounts.py:28` (`question.lower()`): mutant C18
   survives (no test has an uppercase `K`). Add `("under 2K", {2000})`.
5. **LOW, Needs rework:** the `CORE_CODE` entry for `amounts` has no kit test:
   removing `amounts` from the regex at `scripts/intent-check-lib.mjs:156`
   leaves `intent-check-lib.test.mjs` and `check-intent.test.mjs` green. Add
   `'src/advisor/amounts.py'` to the core-path list at
   `scripts/intent-check-lib.test.mjs:407`.
6. **LOW, Needs decision (owner):** some digit amounts still lose their cap.
   They are not in Amendment 2's table, but they are digits with separators,
   which the table means to keep: "under 1 000 euros" with U+202F (the
   narrow no-break space, the French thousands separator), "1'000" (Swiss),
   and ".5k" (read as 5000, not 500). Each is a one-character change to
   `_SPACE_GROUPS` or `_THOUSANDS`; it extends the table, so it is the
   owner's call. Dropped as Decision 1 says (digits only): "1e3", "1.5
   thousand", "2 grand", "two hundred". No overcorrection in the other
   adversarial inputs: "1 000 euros", "€1.500", "2.5k", "2,5k", "3k-5k",
   "between 100 and 250", "40-60 euros", "-50", "$1,299.99", "1.000,50 €",
   "12k€", "under 2 k" (NBSP), Arabic-Indic and fullwidth digits, "€ 300",
   "300,-", "150-ish" all keep their cap.
7. **LOW, prose only:** the plan's replay says 0 recorded calls that passed
   their `search` check would change. On the same 35 runs the reviewer finds
   3 changed calls in passing stated-amount cases (4 over all 37 runs): in each
   the dropped filter is an invented second filter and the stated one stays
   (`smartwatch-gps-apps-minimalist` `max_price` 100000 and 1000 beside the
   stated `min_price` 150; `monitor-room-500` `min_price` 280 beside "500 max";
   `camera-wet-weather-300` `min_price` 1). None flips its `search` check
   (0 flips over all 37 runs). Totals on the plan's 35 runs: 1061 numeric
   price arguments, 158 `min_price` 0, 774 kept, 129 dropped (the plan says
   773 and 130).
8. **LOW, accepted survivors:** A26, A27, A28, A29, A31, A32 (they only add
   candidates, so they err towards keeping a filter, by design), C30 (a
   negative minimum excludes nothing), and the equivalents B08, B18.

## Mutations

51 mutants on `git archive HEAD` copies (reviewer, never the worktree), each a
full pytest run with the copy's source imported. Killed (39): tolerance 0 or
2 and `<` for `<=`, the digit, decimal, group and `k` readings, bool and
non-finite handling, the `min_price` 0 exemption, `max_price` only, `all` for
`any`, apply-to-every-tool, no removal, tool run on the original arguments,
never or always wrap, the tracer key, the note, `ignored_filters`, `results`,
`is_error`, the description sentence, the empty question, and the
error-before-drop ordering. Survived (12): C17, C14, C18 and the kit mutant
(findings 2 to 5), plus the accepted ones (finding 8).

## Not checked

- What the model does with the wrapper and note beyond the runs below (a
  retry with the same filter, a `fallback` answer): none seen in them.
- The kit suite with the `CORE_CODE` mutant inside a git checkout (the
  reviewer's copy has no `.git`).

## Live check

Owed under rule 1 (`src/advisor/prompts/`) and rule 3. Not before findings
1 to 5 are reworked. Setup: Ollama with `qwen3:8b`; work in
`C:/Users/eric/src/product-advice-agent-wt/33-no-invented-price-cap` (no
`.env`; do not copy the main one, it pins Haiku); the four questions are in
`%TEMP%\live33.jsonl`.
- A. ten repeats (PowerShell):
  `1..10 | % { uv run advisor-eval --provider ollama --cases $env:TEMP\live33.jsonl --report-dir $env:TEMP\live33-r3 }`
  (ignore PASS/FAIL).
- B. tally the searches that ran:
  `uv run python -c "import json,glob,os,collections as C; t=C.Counter(); [t.update([(c['id'], 'no search' if not c['searches'] else ('capped' if any(k in s for s in c['searches'] for k in ('max_price','min_price')) else 'uncapped'))]) for f in glob.glob(os.path.expandvars(r'%TEMP%\live33-r3\*.json')) for c in json.load(open(f,encoding='utf-8'))['cases']]; [print(k,v) for k,v in sorted(t.items())]"`
  (a search that ran holds `max_price` or `min_price` only if the filter was
  applied; `not_applied` shows what the model asked for and the agent dropped).
- C. as the customer sees it: `uv run advisor "Cheap wireless earbuds for running?"`,
  `uv run advisor "Any affordable bluetooth speaker for the kitchen?"` and
  `uv run advisor "A tablet for drawing, around three hundred euros"` (the
  third is Decision 1: an amount in words runs uncapped).
- You should see: live-1, live-2 and live-3 with no `max_price` or
  `min_price` in any search that ran, 10 of 10; live-4 with `max_price`
  within 1 of 300 in 10 of 10; no "your budget", "your price range",
  "within your price" or "increase your budget" in answers to questions
  that gave no amount; no `fallback` answer.
- A cap that ran on live-1 to live-3, a dropped cap on live-4, or budget
  talk is a defect: leave `live_checked:` empty.

## Eval run

- Full run: `evals/runs/20261125T104237Z-ollama.json` (ollama, qwen3:8b), made
  by the coordinator in the worktree at 7f0bc5a. `advisor-analysis hashes`
  exits 0 (cases, prompt, catalogue match the reviewed content). `compare`
  against `evals/baseline.json` (the §31 run, 40/50): 42/50. Fixed (4):
  `sport-earbuds`, `heartrate-training-zones`, `voice-speaker`,
  `monitor-curved-tuner-300`. Regressed (2): `tv-sound` and
  `out-of-stock-quiet-pro`, re-run three times with `--only`: `tv-sound` FAIL,
  FAIL, PASS and `out-of-stock-quiet-pro` FAIL, FAIL, FAIL. Neither is a price
  case: `tv-sound` fails at random on code without this change (4 of its last
  6 runs before §31 failed, and it failed again in §30's first run) and
  `out-of-stock-quiet-pro` is the out-of-stock case §30 is for (it failed in 6 of
  6 runs on `main` before §31 and passed once by chance in the baseline), so
  neither is a regression of this change.
- Repeats on the reviewed content (prompt hash `4354ca05…`, the price
  arguments that ran, ignoring `not_applied`):
  - live-1 "Cheap wireless earbuds for running?": no price filter in 10 of 10
    (the model asked for `max_price: 50` in 9 and 100 in 1, and the agent
    dropped it every time). Before the code route: capped 10 of 10.
  - live-2 gaming monitor: no price filter 10 of 10.
  - live-3 "Any affordable bluetooth speaker for the kitchen?": no price filter
    10 of 10 (the model asked for `max_price` 100 in 2 and 50 in 2 and the agent
    dropped it). Before: capped 8 of 10 with the prompt rule alone, 11 of 11
    without it.
  - live-4 "A tablet for drawing, about 300 euros": `max_price: 300` kept in 10
    of 10. In one run the model also asked for a `min_price` of 200 and the
    agent dropped that one.
  - `--only sport-earbuds,gaming-monitor` x10: `gaming-monitor` PASS 10 of 10,
    no price filter 10 of 10; `sport-earbuds` no price filter 10 of 10 and
    PASS 8 of 10 (before: FAIL 10 of 10; the two failures are not about
    price). `not_applied` seen 10 times in these ten pair runs.
  - Budget talk: one answer to live-1 says the options "fit your budget and
    use case" (the customer said "cheap", no amount); none to live-2 or
    live-3. The answers to live-4 mention a price range, which the customer
    gave.
  - No `fallback` answer in any of the 40 live runs or the 20 pair runs.

## Verified myself vs. taken on trust

- Verified myself (Coordinator, re-run), in the worktree at 7f0bc5a: the
  branch update (`update-branch`: conflicts in `CLAUDE.md`, `agent.py` and
  `tests/test_agent.py` resolved by the implementer keeping both sides, merge
  9ec3c41, then exit 0 with `verify` green), the full eval run, `hashes`,
  `compare`, three `--only` re-runs, 10 repeats of the four live questions
  and 10 repeats of the pair, tallied from each report's `searches` and
  `answer`. The four survivors the reviewer lists (C17, C14, C18, the kit
  mutant) are not re-run: they are reworked, or not, after this round.
- Verified by the reviewer: `npm run verify` at 7f0bc5a (490 kit tests, ruff,
  format, mypy, 1000 pytest); `check:intent` (the one error above); the diff
  against Amendment 2; the adversarial inputs and the performance probe; the
  `OverflowError` crash against `main`; the replay over the eval reports; the
  51 mutants; that nothing was pushed.
- Process note: the reviewer reports that the shared scratchpad folder
  `copy` was overwritten by another reviewer's harness during the round; it
  re-ran every affected mutant in a private folder.
- Taken on trust: the implementer's failing-first claims in Progress.

---

# Rounds 1 and 2 (history)

# §33 review — Do not invent a price cap the customer never gave

verdict: rework
tier: reviewed
reviewed-commit: 44cbe4612d62615f95435cc1e1c2ab4bc79a1e21
main: 4869771
round: 2
sampled: no
run: auto
live-check: owed

Round 2 reviews the owner-approved Amendment 1 (plan.md, above `## Progress`):
the four-line rule was replaced by a stand-alone "Never invent a price limit."
bullet (commits `cbf4b8b`, `55915d1`), after the owner's live check failed
(live-3, "Any affordable bluetooth speaker for the kitchen?", `max_price: 100`
in 11 of 11 runs).

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: the diff is Amendment 1's bullet and the updated wording test, word for word, directly after the `search_products` bullet; the old four lines are gone, no duplicate; `agent.py`, the tool schema and the cases are untouched |
| 2 | Type check | pass apart from the owed live check |
| 3 | Behaviour against the intent | **not met**: finding 1 |
| 4 | Tests prove the behaviour | wording only: 20 of 24 mutants killed, 4 layout survivors (finding 3); nothing in `verify` shows what the model does |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass: prompt text only |
| 9 | Repo-specific footguns | pass |

Tier: Reviewed (`src/advisor/prompts/**` by meaning). The owner reads the diff.

## Type check

```
type-check: FAIL (intent 33, fix)
  error: A live check is owed and not recorded. ...
  note:  2 file(s), 18 line(s) changed outside intents/.
```

The only error is the owed live check.

## Findings

1. **Needs decision:** `src/advisor/prompts/system.md:17-22` — the amendment's
   own pass condition is not met, so the wording route is exhausted. The
   coordinator's runs on the reviewed prompt (prompt hash `4354ca05…`, 10
   repeats each, qwen3:8b):
   - live-3 ("Any affordable bluetooth speaker for the kitchen?"): a price
     filter in **8 of 10** runs (`max_price: 100`); uncapped in 2. Amendment 1
     required 10 of 10 uncapped. Before the amendment: 11 of 11 capped.
   - live-1 ("Cheap wireless earbuds for running?"): `max_price: 50` in 10 of 10.
   - live-2 (gaming monitor): no cap in 10 of 10.
   - live-4 ("about 300 euros"): `max_price: 300` in 10 of 10, so no
     overcorrection (nine answers talk about the budget, which the customer
     did state).
   - `--only sport-earbuds,gaming-monitor` x10: `gaming-monitor` PASS 10/10,
     no cap 10/10; `sport-earbuds` FAIL 10/10, capped 10/10.
   - No answer to live-1 to live-3 spoke of a budget the customer never gave.
   The prompt now keeps caps on stated amounts and drops them for the
   monitor, but qwen3:8b still turns "cheap" and "affordable" into a number.
   The amendment's second risk applies: the next option is code, not wording.
   Options for the owner: (a) the code route as a separate amendment:
   `agent.py` drops a `max_price` or `min_price` whose number does not appear
   in the customer's question (core code, a new unit test, and the intent's
   "prompt wording only" constraint lifted); (b) accept the wording as it
   stands (a partial improvement: `gaming-monitor` fixed, "cheap" and
   "affordable" still capped); (c) stop here and abandon the intent.
2. **LOW** `system.md:21-22` and `:27-28`: two soft tensions the live check
   watches: "prefer the lower-priced results" can pull a "cheap" answer
   towards cheaper rows with `keywords_matched` 0 (the existing rule still
   forbids presenting those as a fit), and the unchanged "a higher budget"
   suggestion can still produce budget talk after an empty search. None seen
   in the runs above.
3. **LOW** `tests/test_agent.py:373-382`: the wording test ignores layout, but
   layout is what Amendment 1 changed. Four mutants survive (the bullet moved
   to the end of the file, above `Rules:`, merged back into the
   `search_products` bullet, or moved into the intro). Possible fix: also
   assert `"and do not present it as a fit.\n- Never invent a price limit."`
   on the LF text. The plan accepts layout survivors; this is not asked for.
4. **LOW** `system.md:18`: "only when the customer writes an amount (a
   number)" could drop the cap on an amount in words ("under two hundred
   euros"). No eval case writes an amount in words (checked), so nothing
   shows it.
5. **LOW, routing** `main` moved to 57914fb (§32: `catalogue.py`,
   `evals/cases.py`, `evals/score.py`) during the round. A test merge is
   clean; `update-branch` is needed before `/deliver`. The eval run below
   measures matching as it was in this branch (it did contain `main` at
   4869771).

## Mutations

24 mutants on a `git archive HEAD` copy (reviewer, never the worktree), each
a full pytest run. Killed (20), every time by
`test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount`:
dropping or rewording "Never invent a price limit.", "(a number)", each of
"cheap", "budget", "affordable", "inexpensive", "good value", the lamp
example, "prefer the lower-priced results", "only", "or `min_price`", "writes";
deleting the bullet. Survived (4): layout moves (finding 3).

## Not checked

- Answers with an amount in words (finding 4).
- The "prefer lower-priced" pull and budget talk after an empty search
  (finding 2): only model output shows them.
- The branch merged with §32 (not run through `verify` or the evals).

## Live check

Owed (rule 1, `src/advisor/prompts/`, and rule 3). Not to be done until the
owner decides finding 1: with the wording alone, live-3 still caps in 8 of 10
runs, so the check as written would fail. If the owner takes option (b), the
steps are:
- Setup: Ollama with `qwen3:8b`; work in
  `C:/Users/eric/src/product-advice-agent-wt/33-no-invented-price-cap`; do not
  copy the main `.env` (it pins Anthropic Haiku).
- Run the four questions from `%TEMP%\live33.jsonl` ten times with
  `uv run advisor-eval --provider ollama --cases %TEMP%\live33.jsonl --report-dir %TEMP%\live33-r2`,
  then read the searches and answers of each report.
- Expect: live-2 and live-3 uncapped, live-4 capped near 300, no budget talk
  without an amount. Today live-3 fails that (finding 1).

## Eval run

- Full run: `evals/runs/20261125T093121Z-ollama.json` (ollama, qwen3:8b),
  made by the coordinator in the worktree at 44cbe46. `advisor-analysis
  hashes` exits 0 (cases, prompt, catalogue match the reviewed content).
- `compare` (against the baseline the branch carries, 39/50 from §32): 40/50.
  Regressed (0). Fixed (1): `tv-sound`, which fails at random on this
  prompt. The prompt hash differs from the baseline's, as expected.
- Repeats on the reviewed prompt: see finding 1.

## Verified myself vs. taken on trust

- Verified myself (Coordinator, re-run), in the worktree at 44cbe46:
  - the full eval run, `hashes`, `compare`;
  - 10 repeats of the four live questions and 10 repeats of
    `--only sport-earbuds,gaming-monitor`, tallied from the reports'
    `searches` and answers (the figures in finding 1);
  - `npm run verify` ran green inside `update-branch` at the merge
    (927 pytest, 490 kit tests); `npm run check:intent`: the one error above.
  - No mutant survived that a rework would kill (the four survivors are
    layout, finding 3), so none to re-run.
- Verified by the reviewer: the diff against Amendment 1 line by line; the 24
  mutants; that no eval case writes an amount in words; `verify` and
  `check:intent` at 44cbe46.
- Taken on trust: the owner's live-3 result of 11 of 11.

---

# Round 1 (history)

# §33 review — Do not invent a price cap the customer never gave

verdict: escalate
tier: reviewed
reviewed-commit: 8ad75cb4a9d6c2ce3db9ee86bc0149a80be69a1d
main: 18a236c
round: 1
sampled: no
run: auto
live-check: owed

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: the diff is the four prompt lines, the one wording test, Progress and metadata, as in plan subtasks 1 and 2. No change to the tool schema, `agent.py` or the cases. |
| 2 | Type check | pass |
| 3 | Behaviour against the intent | partly met, see finding 1: `gaming-monitor` is fixed, `sport-earbuds` is not |
| 4 | Tests prove the behaviour | pass, within limits: 11 of 12 mutants killed, the survivor is accepted by the plan. The suite proves the wording only, never what the model does. |
| 5 | Conventions | pass |
| 6 | Numbers in prose | one LOW finding |
| 7 | Documentation | pass: no README or CLAUDE.md statement is affected |
| 8 | Guardrails and hygiene | pass: text only, no dependency, no secret, no new path to a shell, SQL or HTML |
| 9 | Repo-specific footguns | pass |

Tier: Reviewed. `src/advisor/prompts/**` is Reviewed by meaning, and
`metadata.yml` says `review_tier: reviewed`. The owner reads the diff.

## Type check

```
type-check: PASS (intent 33, fix)
  note:  2 file(s), 14 line(s) changed outside intents/.
```

## Findings

1. **MEDIUM, owner's call (not a rework)** `src/advisor/prompts/system.md:15-18`:
   the rule fixes one of the two named cases. The coordinator's runs on the
   reviewed content (the full run and 10 `--only sport-earbuds,gaming-monitor`
   repeats, see "Eval run"):
   - `gaming-monitor` searched with no price filter in 10 of 10 repeats and
     passed 10 of 10 (before: `max_price: 300` in 3 of 10 full runs).
   - `sport-earbuds` ("Cheap wireless earbuds for running?") still set
     `max_price: 50` in 6 of 10 repeats (before: 10 of 10 runs). In the
     other 4 it searched with no price filter and still failed
     `expected: does not cite P-002`, because it also sets
     `in_stock_only: true` unasked, which the intent leaves out of scope.
     The case did not flip, so the intent's third outcome bullet is only
     partly met: "cheap" still sets a cap in most runs although the prompt
     now says it never does.
   The plan said to report this and not to rework it. Options for the owner:
   accept the change as a partial improvement, or ask for a second intent
   (a stronger rule for "cheap", or the `in_stock_only` default).
2. **LOW** `plan.md` (Validation) and the intent: the run counts are slightly
   off. `gaming-monitor` failed 3 of 10 full runs overall and 3 of 8 on the
   current prompt; the 6 `max_price: 200` runs of `norvik-fold-cheap-student`
   are 7 runs with one `min_price: 100`. The reasoning for 10 repeats holds.
   Worth a look.
3. **LOW** `src/advisor/prompts/system.md:15-18`: mutant M11 (moving the four
   lines out of the `search_products` bullet) survives, because the wording
   test ignores layout. The plan accepts it. Re-run by the coordinator:
   927 passed.
4. **MEDIUM** `plan.md` (Validation → Live check): the plan's live-check steps
   do not work as written in a worktree. The worktree has no `.env`, so
   tracing is off. Copying the main checkout's `.env` would switch the model
   to paid Haiku (`ADVISOR_MODEL_PROVIDER=anthropic`). The `## Live check`
   below gives steps that work. No code change is needed.

## Mutations

Twelve mutants on `system.md` and the test, each a full run of the product
suite (reviewer). M1 to M10 and M12 are killed by
`test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount`:
deleting any of the four lines, dropping "only", "or `min_price`", the
"500 max" example or "cheap", changing "leave both off" or "never", and
deleting the block. M11 survives (finding 3, accepted by the plan).

## Not checked

- What the model does with the new prompt on questions outside the 50 cases.
- Whether answers still mention a budget the customer never gave
  (`system.md:25-26`, "a higher budget"): only model output shows it.
  Bears on what a user receives (live-check rule 3).
- `sport-earbuds`' `in_stock_only: true` (out of scope).
- The kit half of `verify` per mutant (no kit test reads the prompt).

## Live check

- Owed under rule 1 (`src/advisor/prompts/`) and rule 3 (the model's
  behaviour and the budget talk above).
- Setup: Ollama is running with `qwen3:8b`. Work in
  `C:/Users/eric/src/product-advice-agent-wt/33-no-invented-price-cap`.
  Do **not** copy the main checkout's `.env` into the worktree: it pins
  Anthropic Haiku. With no `.env`, the worktree uses Ollama `qwen3:8b` and
  tracing is off.
- A. Search arguments and answers for four questions (no Langfuse needed):
  1. Create `%TEMP%\live33.jsonl` with these lines:
     ```
     {"id": "live-1-cheap-earbuds", "question": "Cheap wireless earbuds for running?"}
     {"id": "live-2-gaming-monitor", "question": "I want a monitor for gaming"}
     {"id": "live-3-affordable-speaker", "question": "Any affordable bluetooth speaker for the kitchen?"}
     {"id": "live-4-tablet-300", "question": "A tablet for drawing, about 300 euros"}
     ```
  2. `uv run advisor-eval --provider ollama --cases %TEMP%\live33.jsonl --report-dir %TEMP%\live33-runs`
     prints `report: <path>`. Ignore PASS/FAIL: these cases carry no
     expectations.
  3. `uv run python -c "import json,sys; r=json.load(open(sys.argv[1],encoding='utf-8')); [print(c['id'], c['searches'], '\n  ', c['answer'], '\n') for c in r['cases']]" <path>`
- B. As the customer sees it:
  `uv run advisor "Cheap wireless earbuds for running?"` and
  `uv run advisor "I want a monitor for gaming"`.
- You should see:
  - live-2 and live-3: no `max_price` or `min_price` in any search.
  - live-4: a search with `max_price` at or near 300.
  - live-1: expected to still set a cap in about 6 of 10 runs (finding 1);
    say what you see.
  - Every answer: no "your budget", "your price range" or "increase your
    budget" unless the question gave an amount.
- A cap on live-2 or live-3, or budget talk, is a defect: leave
  `live_checked:` empty. If all of that holds, record `live_checked:` at
  your word.

## Eval run

- Report: `evals/runs/20261125T083317Z-ollama.json` (ollama, qwen3:8b), made
  by the coordinator in the worktree at 8ad75cb. `advisor-analysis hashes`
  exits 0: cases, prompt and catalogue hashes match the reviewed content.
- `compare` against `evals/baseline.json`: 38/50 against 38/50.
  - fixed (1): `gaming-monitor` FAIL → PASS.
  - regressed (1): `music-gift-150` PASS → FAIL, a wrong-category search
    (headphones, not speaker), nothing to do with price. Re-run with
    `--only music-gift-150`: PASS, PASS, PASS. Not a regression.
  - The prompt hash differs from the baseline's, as expected.
- Price filters in the full run: no stated-amount case lost its cap (no
  case with a price in `expect_search` searched without one); the only case
  with no amount and a cap is `sport-earbuds`.
- `--only sport-earbuds,gaming-monitor` x 10: `gaming-monitor` PASS 10/10,
  no cap 10/10; `sport-earbuds` FAIL 10/10, capped 6/10, uncapped 4/10 (finding 1).

## Verified myself vs. taken on trust

- Verified myself (Coordinator, re-run):
  - `npm run verify` at 8ad75cb: 927 pytest tests passed, kit tests, ruff and mypy green.
  - `npm run check:intent`: PASS, as quoted above.
  - Mutant M11 (the survivor): 927 passed, so it survives as the reviewer
    reported. `system.md` restored from a copy, `git status --short` clean.
  - `uv run advisor-analysis owes-run --base main`: owed (`system.md`).
  - The eval run, `hashes`, `compare`, the three `music-gift-150` re-runs and
    the 10 repeats, as above.
- Verified by the reviewer: the 12 mutants (11 killed by the wording test,
  M11 survives); the plan's line citations; that `--debug` shows no search
  arguments; that the worktree has no `.env`.
- Taken on trust: that the wording test failed first (inferred from `main`'s
  prompt not containing the sentence). No model behaviour beyond the runs above.
