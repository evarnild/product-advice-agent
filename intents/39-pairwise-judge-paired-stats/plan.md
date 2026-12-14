<!-- generated-by: product-advice-agent/build-plan@0.2.0 -->
# §39 plan — Pairwise judging and paired statistics for two eval runs

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

Drafted against `main` at `90437c3`. The spec is accepted whole (owner,
2026-12-13), not split, defaults kept (A/B choices in `view-pairs`, trust bar
0.8 on at least 30 owner-decided pairs). The subtasks are ordered so that
**Part 1 (no model: B1-B3, B15-B21 sections 1-3, steps 1-4)** lands green
before **Part 2 (the pairwise judge, the page, validation, section 4,
steps 5-10)**.

## Goal

Let the owner put two eval runs side by side with numbers and not only a flip
list: `advisor-eval --repeat N` writes N ordinary reports; `advisor-analysis
paired` reports code-check, noise and §16-verdict statistics (exact sign test,
per-case rates) over any two sides, each one report or several repeats; and a
pairwise Anthropic judge (both orders, strict parse) with an owner-validated
trust label adds preferences as section 4. Tool only: no policy, gate,
`deliver` or baseline change; no model call in `verify`.

## Risks

- **Tests that pass whatever the code does.** The statistics are easy to test
  against themselves. Every number is pinned to a hand-computed value in the
  test (sign test n=0, 5/0, 6/0, symmetric; Wilson 8/10 = 0.490..0.943; rates
  with unequal repeat counts), and each text line is asserted on the printed
  output, not on an internal value.
- **Order bias the code reintroduces.** Mapping an order's reply back to a side
  is the one place a swap bug hides (it would favour A or B systematically).
  The B7 table is tested for both orders with a fake client that answers
  "1" always (position bias), and the sides are checked in the prompts the
  fake received.
- **The judge seeing what it must not (B4).** A test greps the filled prompt
  for status, check names, report stem, model, §16 reason; the blind page does
  the same for report stems.
- **`run.py` refactor.** `main` is one 190-line function; moving the per-repeat
  part out must leave `--repeat 1` byte-identical (a test compares the report
  with a pre-change golden built from the same fake run; existing
  `tests/test_evals_run.py` stays unchanged and green).
- **Exit-code drift** (0/1/2) in two new commands plus `--repeat`: each code
  has a test.
- **Stale line citations** below: re-check before launch.
- **Same-second stamps.** Repeats of a fake run share `run:<stamp>`; file names
  stay distinct through `-r<k>`; accepted in the spec.
- **A third-party-free statistics module** (no `scipy`): integer maths
  (`math.comb`) for the p value, floats only for Wilson; tests cover large n
  (n=60) so no float overflow or rounding in `2*Σ/2ⁿ` (done with
  `Fraction`/ints, printed to 3 decimals).
- **Stale trust labels.** B20 compares prompt hashes; the four cases
  (trusted, not trusted, missing, changed prompt) are each tested for both
  sections.

## Verified against the codebase

Re-read on `main` at `90437c3`.

- `src/advisor/evals/run.py:180-198` `_parser` (flags `--cases --only
  --report-dir --provider --model --debug`; no `--repeat`).
- `run.py:201` `main(argv, *, env, client_factory, out, err, now,
  tracer_factory)`; `run.py:273-274` `started = now()` and `stamp` once per
  run; `run.py:276-313` the per-case loop, tags list at ~`:279-285`;
  `run.py:301` `return fail(str(e), 1)` on an unreachable model for
  `index == 0`; `run.py:320` total line; `run.py:322-338` the report dict
  (no `repeat` key); `run.py:341` the file name `<stamp>-<provider>.json`;
  `run.py:346` `return 0 if passed == len(results) else 1`.
- `src/advisor/evals/report.py:19-41` `parse_report` rejects a duplicate id
  and a status outside PASS/FAIL/ERROR; other keys are kept as they are, so a
  `repeat` object is accepted unchanged.
- `src/advisor/evals/baseline.py:29` `SOURCE_FIELDS`, `:151` `_form`, `:157`
  `_form_name`, `:161-` `compare` builds its warnings inline
  (`"{key} differs: baseline X, report Y"` plus the hash-form note).
  `baseline_from` keeps only `source`, identity and `cases: {id: status}`, so
  `--a baseline` reads the source report from `evals/runs/`.
- `src/advisor/evals/judge.py:48` `conversation(question, tools, answer)`,
  `:115` `VERDICT_SCHEMA` (reason first), `:123` `parse_verdict` (strict
  `json.loads`), `:212` `Agreement`, `:289` `validation_markdown`,
  `MIN_RATE`/`MIN_CONVERSATIONS` near `:30`.
- `src/advisor/evals/judging.py:47` `InputError`, `:58` `_client` (Anthropic
  only; key checked before the client is built; `--model` may change the
  model), `:143` `_ask` (`schema=`, `ModelError` -> judge error),
  `:151` `_prompt_hash`; judgements are `evals/judgements/<stem>.jsonl` with
  `case_id`, `pass`, `reason`, `model`, `prompt_sha256`, `judged_at`
  (read from the committed `evals/judgements/20261116T094326Z-ollama.jsonl`).
- `src/advisor/evals/labels.py:23-89` the label line model (`label_line`,
  `parse_labels`, last line wins) that B11's pure line format follows.
- `src/advisor/evals/analysis.py:167` `judge-validate` parser, `:173`
  `_judge_options`, `:277` the `view` branch (lazy `from advisor.evals.view
  import make_app, serve`, `serve` injectable), `:322` the judge branch,
  `:352` the `baseline|compare|owes-run|hashes` branch; `main(...,
  client_factory, now, serve, annotations_factory)`.
- `src/advisor/evals/view.py:264` `make_app`, `:489` `serve` (refuses any host
  but 127.0.0.1); only `view.py` and `chat.py` import fasthtml, starlette,
  uvicorn: `tests/test_boundaries.py:123-124`.
- `src/advisor/models/__init__.py:9` `PROVIDER_KEY_ENV = {"anthropic":
  "ANTHROPIC_API_KEY"}`; `models/` is not changed.
- `evals/judge/validation.md` line 3 `**Verdict: not trusted.**` and a line
  `- Prompt sha256: <hash>` (what B20 parses).
- `scripts/intent-check-lib.mjs:157-161` `CORE_CODE` lists only
  `cases|score` under `evals/`; the new modules are not added.
- `tests/test_evals_run.py:49-87` helpers (`Factory`, `ticking_clock`,
  `run(tmp_path, script, *extra, ...)`); `tests/judge_world.py` (`ENV`,
  `RoutedClient`, `run`) are the models for the new test worlds;
  `tests/test_analysis_view.py` uses `starlette.testclient.TestClient`.
- `README.md:140` "Evaluating answers", `:248` "Error analysis", `:335` "An
  LLM judge for one failure mode" (where the new docs go).

## Subtasks

Each ends with `npm run verify` green and is one commit. Tests are written
first in every step.

### Part 1: no model

1. **Statistics core, `src/advisor/evals/paired.py` (pure, new).**
   `sign_test(n, x) -> p` as an exact integer fraction printed to 3 decimals
   (B17), the verdict sentence (`too few to test: n cases differ; at least 6
   are needed`, `no case differs`, `no evidence of a difference`, `B better
   than A`), `rates(values)` and the favour split (B16, rate = successes ÷
   repeats with a value), `wilson(wins, n, z=1.96)`. Also `side_check(reports)`
   (B21 within a side: same `provider`, `model`, three hashes, else an error
   naming field and reports), `pair_cases(a_reports, b_reports)` (pair by id,
   drop an id whose question differs and list it, count one-side-only ids,
   error when none shared), and between-side warnings. For the warnings, add
   `source_warnings(old, new, old_name, new_name)` to `baseline.py` with the
   exact text `compare` builds today, and make `compare` call it with
   `"baseline"`, `"report"` (its behaviour and `tests/test_evals_baseline.py`
   unchanged). Tests: `tests/test_evals_paired.py` (AC8 values, B21 rules).
2. **`advisor-eval --repeat N` (B1-B3), `run.py`.** Move the per-repeat body of
   `main` (from `started = now()` to the return) into a function; loop it N
   times with the same client and settings. N=1 takes the old path (file name,
   report, tags, output unchanged, no `repeat` key). N>1: file
   `<group>-<provider>-r<k>.json`, `repeat: {group, index, of}`, own
   `started`, extra tag `repeat:<k>`, the per-repeat lines, then
   `<p>/<t> passed over <N> repeats`; exit 0 only when all passed in all
   repeats; an unreachable or missing model on the first case of any repeat
   stops the rest with exit 1 (written reports stay); `--repeat` outside
   1..10 exits 2 before any call (no client built). Tests (first, in
   `tests/test_evals_run.py`): AC1 with the fake client and `ticking_clock`;
   `--repeat 1` report equals the report of a run without the flag; 0 and 11
   exit 2 with `Factory.calls == []`; a later repeat failing exits 1; model
   unreachable in repeat 2 stops repeat 3.
3. **`advisor-analysis paired` sections 1-3 (B15, B16-B21 minus section 4).**
   In `paired.py`: the section texts (code checks with per-repeat
   passed/total, mean rate, favour lists such as `gps-watch: a 3/3, b 1/3`,
   ERROR counts; noise, with "one run: per-case noise is not measured";
   §16 verdicts read from `evals/judgements/<stem>.jsonl`, both sides with at
   least one non-null verdict, a report with no file named). B20: the trust
   header for section 3 (parse `evals/judge/validation.md` for
   `**Verdict: trusted.**` and `Prompt sha256`, compare with the judgements'
   `prompt_sha256`; "judge trusted" or "advisory" with the reason). In
   `analysis.py`: the `paired` subparser (`--a`, `--b` with `nargs="+"`,
   `--out`, and `--runs-dir`, `--judgements-dir`, `--pairwise-dir`,
   `--baseline`, `--judge-validation`, `--pairwise-validation` defaulting to
   the committed paths, so tests can point at a temp tree), `--a baseline`
   (B19; missing source report -> exit 2 with the spec's sentence), exit 0
   after printing, 2 on bad input, `--out` writes the same text, nothing else
   written. It calls no model. Section 4 is not printed yet (added in step 9).
   Tests: `tests/test_analysis_paired.py` (AC9 for sections 1-3: order of
   sections, noise only with repeats, missing judgement files named, baseline
   resolution and its missing source, mixed side exit 2, between-side
   warnings in `compare`'s words including the hash-form note, an edited
   question left out and listed, no shared case exit 2, trust label for
   trusted / not trusted / missing / changed prompt, `--out` text equals
   stdout).
4. **Docs for Part 1.** `README.md`: `--repeat` under "Evaluating answers" and a
   `paired` subsection (sections 1-3). `CLAUDE.md` commands and architecture
   name `paired.py` and `--repeat`. (Sections are extended in steps 9 and 10.)

### Part 2: the pairwise judge

5. **`src/advisor/evals/pairwise.py` (pure, new) and the prompt.** Pair text
   (question once, "Answer 1" / "Answer 2", each with its searches, rows and
   answer, built from `judge.conversation`'s per-side text; no status,
   checks, stem, model or §16 verdict), `PAIR_SCHEMA` (`reason` then `better`
   in `"1" | "2" | "tie"`, `additionalProperties: false`), `parse_pair`
   (strict `json.loads`), B7 `outcome(first_order_reply, second_order_reply)`
   with the order-inconsistent flag and errors, B8 case selection
   (same id and question, ERROR on either side not judged, identical answers
   after `strip()` -> tie with "identical answers" and no call), the
   template `src/advisor/evals/prompts/judge-pair.md` (the six B5 points, no
   examples) and its sha256. Tests: `tests/test_evals_pairwise.py` (AC2 one
   assertion per criterion point and a negative scan for the forbidden
   items, AC3, AC4 full table).
6. **`pairwise_judging.py` (I/O) and `judge-pair`.** Reuses `judging._client`,
   `judging.InputError` and an `_ask` variant passing `schema=PAIR_SCHEMA`.
   `judge-pair <a> <b>` and `--a R1 R2 --b R1 R2` (equal counts else exit 2),
   key checked before any call, prints the call count first, then
   `A|B|TIE|ERROR <case>: <reason>` (`(order-inconsistent)`), total, and the
   not-judged list; writes `evals/pairwise/<a>__<b>.jsonl` whole with the B10
   fields; applies step 1's between-side warnings and id/question rules; no
   Langfuse. `analysis.py` gains the subparser and branch (`--model`,
   `--only`, `--runs-dir`-style options, `--pairwise-dir`). Tests:
   `tests/test_analysis_judge_pair.py` (AC5: two calls per case with the
   sides swapped, none for identical or ERROR cases, `--only`, jsonl and
   stdout lines, list form pairs A_k with B_k, unequal counts and missing key
   exit 2 with no call, a `ModelError` in one order gives `error`, "1" always
   (position bias) gives a consistent tie flag false).
7. **The pairwise label line and `view-pairs` (B11, B14).** Pure in
   `pairwise.py`: `pair_label_line`, `parse_pair_labels` (last line per
   `case_id` wins; `choice` a/b/tie), `display_order(case_id, a, b)` (a stable
   hash, never the stems). `view.py` gets `make_pairs_app(a_report, b_report,
   labels_path, now)` and `analysis.py` the `view-pairs <a> <b>` subcommand
   (same lazy import and injectable `serve` as `view`, 127.0.0.1 only; shows
   each judgeable case with the question and both sides as "1" and "2",
   pick 1 / 2 / tie and a note; a save appends one line to
   `evals/pairwise/labels/<a>__<b>.jsonl` with `question`, `answer_a`,
   `answer_b`; the choice is mapped back). Tests: round-trip and last-wins in
   `tests/test_evals_pairwise.py`; `tests/test_analysis_view_pairs.py` with
   `TestClient` (AC6: page text never contains a stem, the display order is
   the same on two requests, a save appends exactly one line and maps the
   choice back for both display orders, a bad choice is refused).
8. **`judge-pair-validate` (B12-B13).** Pure: the 3 x 3 table, rate over
   owner-decided pairs (a judge tie or error is a miss, owner ties outside
   the rate), the trusted / not trusted rule (>= 0.8 and >= 30), the
   disagreement list with note and reason, `validation_markdown`. I/O: read
   every file under `evals/pairwise/labels/` whose two reports are in
   `evals/runs/` (others listed as skipped), judge each as in step 6, write
   `evals/pairwise/validation.md` whole (with `Verdict`, model and prompt
   sha256 lines in the form B20 parses). Tests:
   `tests/test_analysis_judge_pair_validate.py` (AC7: boundaries at 29/30
   pairs and 0.79/0.80, ties and errors as misses, owner ties out of the
   rate, skipped file listed, exit 2 without the key and no call).
9. **Section 4 of `paired` (B18.4, B20).** Read `evals/pairwise/<a>__<b>.jsonl`
   per pair (A_k, B_k), the reverse name read with sides swapped, net count
   per case, wins/losses/ties of B, B17 on wins vs losses, Wilson interval on
   decided cases with the tie share, error and order-inconsistent counts,
   "run judge-pair" for a missing file, the trust header from
   `evals/pairwise/validation.md`. Tests extend
   `tests/test_analysis_paired.py` (AC9 rest: reversed file read swapped,
   missing file named, repeats, the four trust-label cases, section order).
10. **Boundaries and docs.** `tests/test_boundaries.py`: assert the new pure
    modules (`paired.py`, `pairwise.py`) load neither langfuse nor anthropic
    nor the web framework, `pairwise_judging.py` imports no SDK, and the
    existing importer sets are unchanged (AC10). `README.md`: `judge-pair`,
    `view-pairs`, `judge-pair-validate`, `paired` section 4 and
    `evals/pairwise/` (AC11). `CLAUDE.md` commands and architecture name
    `pairwise.py`, `pairwise_judging.py`, `paired.py`. `REVIEW-POLICY.md`
    untouched.

## Tests

New files: `tests/test_evals_paired.py`, `tests/test_evals_pairwise.py`,
`tests/test_analysis_paired.py`, `tests/test_analysis_judge_pair.py`,
`tests/test_analysis_view_pairs.py`, `tests/test_analysis_judge_pair_validate.py`,
plus additions to `tests/test_evals_run.py` and `tests/test_boundaries.py`.
All model calls use `ScriptedModelClient` or a routed fake (`tests/judge_world.py`
style) and assert on the prompts it received; `tests/conftest.py` blocks
sockets. Run reports and judgement files are small fixtures written under
`tmp_path`, never `evals/`.

Mutation guide (the test that fails if the line is mutated):

- B1 N=1 unchanged: golden report equality. B2 names/fields/tags: AC1 test
  reads file names, `repeat` object, distinct `started`, tag list on the
  recording tracer factory. B3 exit codes: one test each.
- B4: forbidden-text scan of the filled prompt; B5: one assertion per point on
  the template; B6: AC3 cases; B7: the 4x4 reply table plus the swap check on
  received prompts; B8: ERROR, identical answers, `--only`, question edited.
- B9-B10: stdout lines, call-count line first, jsonl fields, unequal counts,
  missing key. B11: round trip, blind page, mapping both orders. B12-B13:
  boundaries, miss rules. B14: boundary test stays at
  `{"evals/view.py", "chat.py"}`.
- B16-B17: hand values (n=0; 5/0 -> 0.0625 "too few"; 6/0 -> 0.031; symmetric
  -> 1.000; n=60 large value); unequal repeat counts. Wilson 8/10.
- B18: each section's text, the `a 3/3, b 1/3` form, the noise rule, the
  `missing file` messages. B19: baseline resolved and missing source exit 2
  with the exact words. B20: four labels per section. B21: mixed side exit 2
  naming field and reports, warnings equal `compare`'s text for the same
  fields (a shared test of `source_warnings` and `compare`).
- `paired` writes nothing without `--out` (a directory snapshot before/after)
  and calls no model (`client_factory` that raises).

## Validation

- `npm run verify` green after every step.
- `npm run check:intent` PASS.
- Tiers and checks: none of the touched paths is Reviewed by path
  (`src/advisor/prompts/**`, `guardrails.py`, `cli.py`, `chat.py`, `config.py`,
  `.env.example`, `tracing.py` are untouched). `src/advisor/evals/prompts/judge-pair.md`
  is under `evals/prompts/`, not `src/advisor/prompts/`, so it is Attested
  with the rest of `src/**`; the owner may still raise it with `review_tier:`
  because the prompt shapes a model decision. `README.md` wording and
  `CLAUDE.md` are Automated/Attested. No live-check rule 1 path is touched,
  and `models/` does not change. No `EVAL_PATHS` entry is touched
  (`run.py`, `analysis.py`, `view.py`, `baseline.py` and the new modules are
  not in it), so no eval run is owed.
- Live check: not owed by path. Rule 3 may make AC12 one (model output on real
  input): the owner, paid, runs `advisor-eval --repeat 3` on two
  configurations, `advisor-analysis judge-pair` on the pairs, labels at least
  30 pairs in `view-pairs`, runs `judge-pair-validate`, commits
  `evals/pairwise/validation.md` whatever its verdict, and runs `paired`
  to see all four sections. `/review` decides.

## Assumptions I made

- **No new dependency.** `math.comb`, `fractions`, integers and `math.sqrt`
  suffice; FastHTML is already a dependency of `view.py`.
- **`baseline.py` gains `source_warnings`** (a refactor of `compare`'s inline
  warnings, same text) so `paired` and `judge-pair` use "compare's words"
  from one place; `compare`'s output is pinned by its existing tests.
- **Extra path options** (`--runs-dir`, `--judgements-dir`, `--pairwise-dir`,
  validation paths, `--baseline`) default to the committed locations and exist
  only so tests need no cwd change.
- **Report names on the command line are file paths**; the stem
  (`path.stem`) is the report's name in file names, as `judging` does.
  `__` splits a pair file name once; stems today hold none.
- **Identical-answer ties** are written with both `orders` entries as
  `better: "tie"`, reason "identical answers", and `consistent: true`; the
  spec fixes only the outcome and reason.
- **`view-pairs` shows each side as the judge sees it** (the searches with
  rows and the answer, via the same pure text), with no status, checks or
  report name.
- **`judge-pair-validate` takes `--model`** like `judge-validate` (the
  spec: the model is named in `validation.md`).
- **The eval prompt `judge-pair.md`** is not under `src/advisor/prompts/**`,
  so no live check by rule 1.
- **`paired` without section 4 between steps 3 and 9** is an intermediate
  commit state only; the finished command prints all four.

## Questions (with defaults)

1. Does B21's within-side check (same provider, model, hashes) also apply to
   the list form of `judge-pair --a R1 R2 --b R1 R2`? The spec names only the
   between-side warnings and the id/question rules for `judge-pair`.
   Default: yes, the same exit 2, because a side must be one configuration.
2. Should `view-pairs` show only `PASS`-or-any status cases? Default: all
   judgeable cases (B8), no status shown.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-13: steps 1-10 (implementer)

Commits (one per step, in order): step 1 `84dc23f`, step 2 `8cbedeb`, step 3
`366adf9`, step 4 `cc0694b`, step 5 `fcbdaa1`, step 6 `277e1e5`, step 7 `e9551de`,
step 8 `140af8c`, step 9 `5f76ec5`, step 10 (this branch's tip before the
bookkeeping commit; see `git log`).

- **1** `evals/paired.py`: `sign_test` (integers, `Fraction`), `format_p`,
  `sign_sentence`, `wilson`, `rate`/`favour`, `side_check`, `between_warnings`,
  `pair_cases`; `baseline.source_warnings` extracted from `compare` (same text).
- **2** `advisor-eval --repeat N`: the per-repeat body is `_run_once`; N=1 is the
  old path byte for byte (a test compares the two report files). `--repeat` outside
  1..10 exits 2 before a client is built.
- **3** `paired` sections 1-3 and the trust label; `paired_command.py` (I/O),
  `tests/paired_world.py` (test tree helper).
- **4** README and CLAUDE.md for `--repeat` and `paired`.
- **5** `pairwise.py` (pair text, `PAIR_SCHEMA`, `parse_pair`, `outcome`,
  `select_cases`), `prompts/judge-pair.md`; `judge.side_text` split out of
  `judge.conversation` (same output).
- **6** `pairwise_judging.py` and `judge-pair`.
- **7** pair label line, `display_order`, `make_pairs_app` in `view.py`, `view-pairs`.
- **8** `pair_agreement`, `validation_markdown`, `judge-pair-validate`.
- **9** `paired` section 4 and its trust label.
- **10** boundary tests; README and CLAUDE.md for the pairwise commands.

Tests: 1304 passed in `uv run pytest` (was 1135 before step 1; +169). Kit tests: 500
pass. Final `npm run verify` green; `npm run check:intent` type-check PASS.
Mutants tried (each killed by the new tests, restored by copy): sign-test sum bound
and the 6-case minimum, Wilson z, reversed-file swap, net sign in section 4, the
order mapping, the order-inconsistent flag, identical-answers strip, the 30-pair
and 0.8 bounds, a judge tie counted as a hit, the `repeat:<k>` tag, `MAX_REPEAT`,
and `source_warnings` inversion.

Divergences and choices (none changes the spec):

- The paired command's I/O is a new `evals/paired_command.py` (the plan put it in
  `analysis.py`); `analysis.py` only has the subparsers and a thin dispatch.
- Between steps I ran `npm run verify:product` (the product half, which holds every
  changed file) and the full `npm run verify` after steps 4 and 10; the kit half
  (`node --test`, ~4 min) does not read Python. One kit test
  (`runBounded: a survivor of the tree kill`, `scripts/remote-io.test.mjs`) failed
  once under load after step 4 and passed alone and on the final full run.
- Step 3's first commit was amended once (a line over the ruff limit in a test
  helper) before step 4.
- Defaults taken for the plan's two questions: the within-side check also applies
  to the list form of `judge-pair`; `view-pairs` shows every judgeable case, no status.

Assumptions beyond the plan:

- `judge-pair --only` naming an id in neither report exits 2 (like `advisor-eval`).
- In `judge-pair` lines, `consistent` is false only for an order-inconsistent tie; a
  judge error has `consistent: true` and `outcome: null`.
- `judge-pair-validate` skips a label whose stored answers differ from the reports'
  (the owner chose between other answers) and lists it; the validation also lists
  files with a bad name or a missing report.
- With several pairs `judge-pair` prints `pair k: <a> (a) against <b> (b)` before
  each block and writes one file per pair.
- The tool-call count line is the first output line, before any warning.
- p values print with Python's `.3f` (half to even on an exact tie, so 0.0625 prints
  `0.062`; the exact fraction is tested).
- In section 1 the passed/total per repeat and the ERROR count are over the paired
  cases (the ids that survive the question and one-side-only rules).

### 2026-12-14: review round 1 rework (implementer)

Tests only, no behaviour change. (1) The noise test now has a repeated side with a
case at 0/3 and others at 3/3 and asserts neither is listed (count 1 of 12). (2)
`display_order`'s test varies the b stem too. (3) `judge.conversation` is pinned to
its exact text. (4) `trust_label(trusted validation, [])` asserts "no prompt hash to
match the validation against". (5) The test count above is corrected to 1135 before
step 1 (+169). Mutants killed, restored by copy: M24 (`0 <= r[0]`), P14 (b stem
dropped from the hash), G1 (`\n\n` to `\n`), M19 (dropping `or not used`). The four
"Worth a look" items were left alone.

### 2026-12-14: review round 2 rework (implementer)

Test only. `trust_label("**Verdict: trusted.**\n", ["HASH"])` (no `Prompt sha256` line)
is asserted to give "advisory (no prompt hash to match the validation against)"; mutant
M19b (`if not used:`) is killed, source restored by copy. P15 and the "Worth a look"
items left alone.

### 2026-12-14: review round 3 rework (implementer)

Test only. `trust_label(trusted text, ["HASH", "OTHER"])` is asserted to give "advisory
(the validation was of a different prompt)", proving B20's equality for mixed hashes.
Mutant T3 (`if not used & {recorded[0]}:`) is killed, source restored by copy. T4, P15
and the "Worth a look" items left alone.

### 2026-12-14: review round 4 rework (implementer)

Tests only, `src/` untouched. Added `test_an_empty_judgement_file_is_not_a_missing_one`
(`tests/test_analysis_paired.py`: b1's judgements file is `"\n"`; no "no judgements file"
line, "0 cases have a verdict on both sides") and `test_only_also_narrows_the_ids_only_in_b`
(`tests/test_analysis_judge_pair.py`: report b has an id `q` that a lacks; `--only y`
prints no "q: not judged" line, while without `--only` it prints "q: not judged: only in b").
Mutant Q26 (`if not rows:`) is killed by the first, P6 (the `--only` filter dropped on
b-only ids) by the second, each source restored by copy. Q26 and P6 closed; J13, P24 and
J15 left alone.
