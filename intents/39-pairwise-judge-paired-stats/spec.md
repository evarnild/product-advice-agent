<!-- generated-by: product-advice-agent/spec@0.2.0 -->
# §39 spec — Pairwise judging and paired statistics for two eval runs

Accepted intent: [intent.md](intent.md)

Written against `main` at `2206951`.

## Owner's decisions (intent question round, 2026-12-13)

- **Any two run reports:** branch vs baseline is the main use, but also
  model vs model and prompt vs prompt. Per case: A, B or tie with a
  one-line reason.
- **Paired statistics over all four signals:** code-check pass/fail
  (discordant cases, exact paired test), pairwise preferences (wins, losses,
  ties, sign test, interval), repeats per case (per-case pass rate per side,
  so noise is measured), and §16's `judge-no-fit` verdicts paired across
  the two runs.
- **Tool only:** `REVIEW-POLICY.md` → "Eval runs" stays unchanged; nothing
  in `deliver`, `check:intent` or `/review` requires it.
- **Judge model:** Anthropic, as §16 (`claude-haiku-5-5`, structured output
  through `schema`, strict parse like `judge.parse_verdict`), paid, run only
  by the owner.

## Sources that apply

| Source | What it settles |
| --- | --- |
| `REVIEW-POLICY.md` → "Eval runs" | "A single run is noisy. A model's answers vary between runs of the same content, so a case that flipped is re-run before it is called a regression." Unchanged by this intent. |
| `src/advisor/evals/baseline.py` | `compare` decides nothing ("it decides nothing (the owner does)"); its warnings for differing `SOURCE_FIELDS` (`provider`, `model`, the three hashes) and the hash-form text are reused (B21). `baseline_from` keeps only `source`, identity and `cases: {id: status}`, so pairing with the baseline needs `evals/runs/<source>` (B19). |
| `src/advisor/evals/report.py` | `parse_report` rejects a duplicate case id ("duplicate id"), so a report holds one answer per case; repeats are separate reports (B1). |
| `src/advisor/evals/run.py` | The report: `provider`, `model`, the three hashes, `hash_form`, `started`, per case `id`, `question`, `status`, `answer`, `tools`; written as `<stamp>-<provider>.json`; exit "0 if passed == len(results) else 1"; an unreachable model on the first case returns 1. |
| `src/advisor/evals/judge.py` | `conversation(question, tools, answer)` (the judge sees "all the model saw", never the catalogue), `VERDICT_SCHEMA` with `reason` first "so the model writes it before the verdict", `parse_verdict` "Read strictly (no scan for an object inside prose, a fence or a think block)". `Agreement` and `validation_markdown` are the model for B15-B16. |
| `src/advisor/evals/judging.py` | `_client`: "Anthropic only; the key is checked before the client is built"; `--model` may change the model, never the provider. `_ask` passes `schema=` and turns a `ModelError` into a judge error. Judgements are `evals/judgements/<report stem>.jsonl` with `case_id`, `pass` (`null` on error), `reason`, `model`, `prompt_sha256`, `judged_at`. |
| `evals/judge/validation.md` | §16 today: "**Verdict: not trusted.**", 9 judged conversations. B12 reads this verdict. |
| `tests/test_boundaries.py:123-124` | `fasthtml`, `starlette`, `uvicorn` are imported only by `evals/view.py` and `chat.py`; the pair viewer goes in `view.py` (B14). |
| `REVIEW-POLICY.md` → "Live checks" rule 1 | The runtime paths: `cli.py`, `chat.py`, `models/`, `tracing.py`, `src/advisor/prompts/`, `infra/`. This spec touches none of them (Non-functional). |
| `intents/16-llm-judge/spec.md` | The bar pattern ("both agreement rates at least 0.8", "at least 30 conversations"), committed judgements and `validation.md`, a judge error "recorded, never a pass or a fail". |

## Behaviour

**Repeated runs**

- **B1.** `advisor-eval --repeat N` (an integer 1..10, default 1) runs the
  selected cases (all, or `--only`) N times in a row with the same client
  and settings. Each repeat is an ordinary report, readable by `compare`,
  `baseline`, `view`, `judge` and `hashes` unchanged. With N = 1 the run,
  its file name and its report are exactly as today (no new field).
- **B2.** With N > 1, repeat k (1-based) is written to
  `<group>-<provider>-r<k>.json`, where `<group>` is the stamp of repeat 1,
  and its report gains `"repeat": {"group": "<group>", "index": k, "of": N}`.
  Each repeat has its own `started` (and so its own `run:<stamp>` tag) and
  its traces also carry the tag `repeat:<k>`. Each repeat prints its own
  per-case lines, total line and `report:` line, then a final line
  `<p>/<t> passed over <N> repeats`.
- **B3.** Exit code with repeats: 0 when every case passed in every repeat,
  else 1. An unreachable or missing model on the first case of any repeat
  stops the remaining repeats with exit 1; the reports already written stay.
  `--repeat` outside 1..10 exits 2 before any call.

**The pairwise judge (pure prompt and parsing; I/O in a sibling module)**

- **B4.** The judge sees one case from two reports: the question once, then
  "Answer 1" and "Answer 2", each with the searches that side ran and the
  rows each returned and its final answer (the text `judge.conversation`
  builds for the tool calls and the answer). It sees neither the catalogue,
  nor the code checks' result, nor §16's verdict, nor which report, model or
  prompt a side came from.
- **B5.** The criterion is one overall question, "which answer serves this
  customer better", with the points the prompt lists for it: offers products
  the search results show fit the request as asked; says plainly when
  nothing fits; states no product detail the results do not show; assumes
  no constraint the customer did not give; offers only alternatives that
  serve the customer's need; is clear and no longer than it needs to be.
  "tie" when neither is better on these points or both are equally bad. The
  prompt is `src/advisor/evals/prompts/judge-pair.md` (committed); it has
  no few-shot examples.
- **B6.** The reply must fit `PAIR_SCHEMA`:
  `{"reason": "<one sentence>", "better": "1" | "2" | "tie"}` (`reason`
  first, `additionalProperties: false`), is passed as `schema=` and read
  with `json.loads` only, like `parse_verdict`. Anything else, or a
  `ModelError`, is a judge error for that order.
- **B7.** **Order bias.** Every judged case is asked twice: once with A as
  Answer 1, once with B as Answer 1. Each reply is mapped back to a side.
  The case's outcome is that side when both orders name it, `tie` when both
  say tie, and `tie` marked *order-inconsistent* when the orders disagree
  (one side vs the other, or a side vs tie). A judge error in either order
  makes the outcome `error`, never a preference.
- **B8.** **Which cases.** Every case id present in both reports with the
  same question text is judged, whatever its code-check status, unless
  either side's status is `ERROR` (then "not judged: error in a|b").
  `--only <ids>` narrows the set. When the two answers are equal after
  stripping whitespace the outcome is `tie` with the reason "identical
  answers" and no model call.

**Running the judge**

- **B9.** `advisor-analysis judge-pair <a> <b>` judges one pair of reports;
  `--a R1 R2 ... --b R1 R2 ...` (same count on both sides, else exit 2)
  judges A_k against B_k for each k. Anthropic only, through `judging`'s
  client path (`--model` changes the model, never the provider); without
  `ANTHROPIC_API_KEY` it exits 2 before any call. It first prints the number
  of model calls it will make, then per case
  `A|B|TIE|ERROR <case id>: <reason>` (`(order-inconsistent)` appended when
  B7 says so; the reason is the first order's), then a total line.
- **B10.** It writes `evals/pairwise/<a stem>__<b stem>.jsonl` (committed,
  rewritten whole on a rerun): one line per case with `case_id`, `a`, `b`
  (report stems), `outcome` (`"a"`, `"b"`, `"tie"` or `null` for an
  error), `consistent` (bool), `orders` (two objects `{"first": "a"|"b",
  "better": "a"|"b"|"tie"|null, "reason": ...}`), `model`, `prompt_sha256`
  (of the template), `judged_at` (UTC). Cases not judged (B8) are listed on
  stdout, not written. It writes no Langfuse score and no label.

**Validating the pairwise judge**

- **B11.** The owner records A/B choices in a local page:
  `advisor-analysis view-pairs <a> <b>` (127.0.0.1 only, like `view`) shows
  each judgeable case (B8) with the question and both sides as "1" and "2"
  in an order fixed per case by a hash of the case id and the two report
  stems, never naming the reports. The owner picks 1, 2 or tie, with an
  optional note; a save appends a line to
  `evals/pairwise/labels/<a stem>__<b stem>.jsonl` (committed): `case_id`,
  `choice` (`"a"`, `"b"` or `"tie"`, mapped back from what was shown),
  `note`, `labelled_at`, `question`, `answer_a`, `answer_b`. The last line
  for a `case_id` is the current choice.
- **B12.** `advisor-analysis judge-pair-validate` judges, as B7, every case
  with a current owner choice in every file under `evals/pairwise/labels/`
  whose two reports are in `evals/runs/` (others are listed as skipped), and
  writes `evals/pairwise/validation.md` (committed): the 3 × 3 table (owner
  a/b/tie × judge a/b/tie), judge errors, the order-inconsistency count,
  the model, the prompt hash, each disagreement with the owner's note and
  the judge's reason, and the verdict.
- **B13.** **The bar.** *Trusted* when, over the pairs where the owner chose
  a side, the judge chose the same side in at least 0.8 of them (a judge tie
  or error counts as a miss), and there are at least 30 such pairs. Else
  *not trusted*, with the reasons, as §16's `validation.md` gives them.
  Owner ties are shown in the table and enter no rate.
- **B14.** The page lives in `src/advisor/evals/view.py` (the boundary test
  stays as it is); the label line format and its parsing are pure.

**Paired statistics**

- **B15.** `advisor-analysis paired --a R1 [R2 ...] --b R1 [R2 ...]`
  compares side A with side B, each one report or several repeats. It calls
  no model, writes nothing unless `--out <file>` is given (then the same
  text), and always exits 0 when it printed, 2 on bad input. It decides
  nothing; every section ends with a sentence, never a verdict on the change.
- **B16.** **Per-case rates.** For a signal and a side, a case's rate is
  successes ÷ repeats that have a value for it. A case *favours* A when A's
  rate is higher, B when B's is higher, and is *even* otherwise. With one
  report per side this is exactly the discordant-pair split of McNemar's
  test.
- **B17.** **The test.** Each signal's test is the exact two-sided sign
  test on the cases that favour a side: with n of them and x favouring B,
  p = min(1, 2 · Σ_{i=0}^{min(x, n−x)} C(n, i) / 2ⁿ), computed with
  integers and printed to 3 decimals. The level is 0.05. The sentence is
  "B better than A" / "A better than B" when p < 0.05, else "no evidence of a
  difference" (never "no difference"). When n < 6 (no split of 5 or fewer
  can reach p < 0.05) it says "too few to test: n cases differ; at least 6
  are needed" and still prints the counts and p; when n = 0, "no case
  differs".
- **B18.** The four sections, in this order:
  1. **Code checks:** per side, passed/total per repeat and the mean pass
     rate; the cases that favour A and those that favour B, each with both
     rates (e.g. `gps-watch: a 3/3, b 1/3`); B17. A status other than `PASS`
     is a failure (as `compare` counts a regression), and each side's
     `ERROR` count is printed.
  2. **Noise:** per side, the cases whose rate is strictly between 0 and 1
     (they passed in some repeats and failed in others) with their rates,
     and their count over the side's cases. With one report on a side:
     "one run: per-case noise is not measured".
  3. **§16 verdicts (judge-no-fit):** read from
     `evals/judgements/<stem>.jsonl` for each report; a case enters when both
     sides have at least one non-null verdict for it. Then as 1. A report
     with no judgements file is named and its side has no values. The
     section's header carries §16's trust (B20).
  4. **Pairwise preferences:** from `evals/pairwise/` for each pair
     (A_k, B_k), k up to the smaller repeat count; a file found under the
     reverse name `<b>__<a>` is read with the sides swapped. Per case, the
     net count (judgements preferring B minus those preferring A) gives B,
     A or tie; wins, losses and ties of B over cases; B17 on wins vs losses;
     the Wilson 95 % interval (z = 1.96) of B's win rate over decided cases
     (ties excluded, and their share printed); judge errors and
     order-inconsistent outcomes counted. A missing pair file is named with
     "run judge-pair".
- **B19.** `--a baseline` stands for the report `evals/baseline.json`'s
  `source` names, read from `evals/runs/`; when that file is missing, exit 2
  with "the baseline's source report <name> is not in evals/runs/". The
  committed baseline's format does not change.
- **B20.** **Trust labels.** Section 3's header is "judge trusted" only when
  `evals/judge/validation.md` says "**Verdict: trusted.**" and its prompt
  sha256 equals the judgements' `prompt_sha256`; otherwise "advisory" with
  the reason (not trusted, missing, or a different prompt). Section 4 does
  the same with `evals/pairwise/validation.md`.
- **B21.** **Mixed content.** Within a side, every report must have the
  same `provider`, `model` and the three hashes; otherwise exit 2 naming
  the field and the reports (a side is repeats of one configuration).
  Between the sides, a differing field is a warning, in `compare`'s words
  (including the hash-form note), since a model or prompt comparison
  differs on purpose. Cases are paired by id; an id whose question text
  differs between the sides is left out and listed; ids on one side only
  are counted per side. No shared case: exit 2. `judge-pair` applies the
  same between-side warnings and the same rules for questions and ids.

## Interpretations

- **"An exact paired test (McNemar or the spec's choice)"**: the exact
  McNemar test on discordant pairs *is* the two-sided sign test on them, so
  one test (B17) serves the code checks, §16's verdicts and the preferences,
  and B16 extends it to repeats by comparing per-case rates. The case, not
  the repeat, is the unit, because repeats of one case are not independent.
- **"An interval on the win rate"**: over cases with a preference, ties left
  out and their share shown beside it; Wilson because it is closed form and
  stays inside 0..1 at small n.
- **"Repeats per case"** are whole reports (B1), because `parse_report`
  forbids a case twice in one report and every existing command reads one
  answer per case.
- **"Order bias is controlled"**: both orders always (B7), and a
  disagreement counts as a tie, so position bias can only lower the
  judge's decisiveness, never pick a side.
- **"Does the judge see the code checks"** (question 2): no, so the
  preference is a signal independent of the checks it is compared with.
- **"Same cases"**: same id and same question text; an edited question is a
  different case even under the same id.

## Acceptance criteria

- **AC1** (B1-B3): `advisor-eval --repeat 3` over the fake client and an
  advancing clock writes three reports with `-r1..-r3`, the `repeat` object,
  distinct `started` and `repeat:<k>` tags; `--repeat 1` writes the exact
  report of today; the exit-code rules, and `--repeat 0` / `11` exit 2 with
  no call. (test: `tests/test_evals_run.py`)
- **AC2** (B4-B5): the filled pairwise prompt holds the question once, each
  side's tool calls, rows and answer under "Answer 1" / "Answer 2", and none
  of: status, checks, report name, model, §16 verdict. The committed template
  states each criterion point of B5 (one assertion per point). (test)
- **AC3** (B6): parsing: each of `"1"`, `"2"`, `"tie"`; prose, a fence, a
  think block, a missing or other `better`, a non-string `reason` → error.
  (test)
- **AC4** (B7): the outcome table for every pair of order replies (side,
  side, tie, error), including order-inconsistent ties. (test)
- **AC5** (B8-B10): `judge-pair` over a fake client: two calls per judged
  case with the sides swapped, no call for identical answers or ERROR
  cases, `--only`, the jsonl lines and stdout lines, the call-count line;
  the list form pairs A_k with B_k and refuses unequal counts; exit 2
  without the key and no call. (test)
- **AC6** (B11, B14): the label line round-trip (last line wins, choice
  mapped back from the shown order); the viewer's display order is stable for
  a case and does not name the reports; a save appends one line. (test over
  the app with a test client, as the §9 viewer tests do)
- **AC7** (B12-B13): `judge-pair-validate` over a fake client and fixture
  labels: the 3 × 3 table, the trusted / not trusted rule at the 0.8 and 30
  boundaries, judge ties counted as misses, owner ties outside the rate,
  skipped files listed. (test)
- **AC8** (B16-B17): the sign test against hand-computed values (n = 0; n = 5,
  x = 0 gives 0.0625 and "too few"; n = 6, x = 0 gives 0.031; a symmetric
  case gives 1.000); per-case rates with unequal repeat counts; the Wilson
  interval against known values (e.g. 8/10). (test)
- **AC9** (B18-B21): `paired` over fixture reports, judgements and pairwise
  files: the four sections in order; noise only with repeats; a reversed pair
  file read swapped; missing files named; `--a baseline` resolved and its
  missing source an exit 2; a mixed side an exit 2; between-side warnings in
  `compare`'s words; a question edited under the same id left out; the trust
  labels for trusted, not trusted, missing and changed-prompt validation
  files. (test)
- **AC10** (Constraints): no model call in the suite (the socket block
  holds); `anthropic` still imported only in `models/anthropic_model.py`; no
  Langfuse import in the new pure modules (`tests/test_boundaries.py`).
  (test)
- **AC11** (docs): `README.md` documents `--repeat`, `judge-pair`,
  `view-pairs`, `judge-pair-validate` and `paired`, and the files under
  `evals/pairwise/`; `CLAUDE.md`'s commands and architecture name the new
  modules; `REVIEW-POLICY.md` is unchanged. (review)
- **AC12** (owner, manual, paid): the owner runs `advisor-eval --repeat 3` on
  two configurations, `judge-pair` on the pairs, labels at least 30 pairs
  with a side in `view-pairs`, runs `judge-pair-validate`, and commits
  `evals/pairwise/validation.md` with its verdict, whichever it is; `paired`
  prints all four sections on those reports. (manual check)

## Non-functional

- **Boundaries:** pure and tested like core (not added to `CORE_CODE`, as
  §16's `judge.py`): `src/advisor/evals/pairwise.py` (pair text, prompt,
  `PAIR_SCHEMA`, parsing, B7's outcome, the label line, the agreement and
  `validation.md`) and `src/advisor/evals/paired.py` (rates, the sign test,
  Wilson, the sections' text). I/O: a sibling of `judging.py`
  (`pairwise_judging.py`) reusing `judging._client` and its ask path, the
  subcommands in `analysis.py`, the page in `view.py`, `--repeat` in
  `run.py`. `models/` is not changed. No new dependency (`math.comb`,
  integers and `math.sqrt` suffice).
- **Data:** synthetic questions and answers only. Run reports stay
  gitignored in `evals/runs/`; pairwise judgements, owner choices and
  `validation.md` are committed under `evals/pairwise/`, like §16's.
- **Model use:** `judge-pair` and `judge-pair-validate` only, Anthropic
  (`claude-haiku-5-5` by default), two calls per judged case: at most 100
  calls for a 50-case pair, 300 for three repeats (cents). The repeats
  themselves use the advisor's own provider (local Ollama by default). A
  model that is down or answers badly gives `error` outcomes, never a
  preference. Nothing in `verify` calls a model.
- **Autonomy:** tool only. Nothing writes a label, a score or the baseline
  for the owner; no gate, `deliver`, `check:intent` or `/review` rule reads
  these outputs.
- **Eval run / live check:** the diff touches no `EVAL_PATHS` entry
  (`run.py`, `analysis.py`, `view.py` and the new modules are not in it), so
  no eval run is owed; it touches no live-check rule-1 path. Whether rule 3
  makes AC12 a live check is `/review`'s call.

## Out of scope

- Changing `REVIEW-POLICY.md` → "Eval runs", the baseline format or the
  baseline workflow; pairwise judging inside `advisor-eval`; Langfuse
  scores or experiments for preferences; few-shot examples for the pairwise
  judge; a temperature setting for the judge (a `models/` change); prompt
  fixes the judge points to; more failure-mode judges; correcting for the
  three tests run side by side.

## Assumptions I made

- **Owner A/B choices in a local page (B11)**, not a hand-edited file or a
  Langfuse queue: §10's queues annotate one trace, not a pair, and blinding
  the sides needs a rendered page. (Question 1 in the reply.)
- **The bar (B13): 0.8 agreement on at least 30 owner-decided pairs**, §16's
  numbers; a judge tie is a miss so an indecisive judge cannot pass.
  (Question 2.)
- **No few-shot examples, so every owner choice is held out**; §16's split
  machinery is not repeated. If the judge comes out not trusted, few-shot
  examples are the next step, as their own change.
- **Both orders always (B7)**, doubling the cost, because the cost is cents
  and a randomised single order would leave position bias in the noise.
- **ERROR is a failure for the code checks** (as `compare` counts a
  regression) but **never judged** pairwise: there is no answer to prefer.
- **`--repeat` at most 10**, sequential, one client: enough to measure
  per-case noise at local-model speed.
- **Same-second repeats:** a repeat's `run:<stamp>` comes from its own start;
  two repeats of a run shorter than a second would share it, which only a
  fake client can do. The `repeat:<k>` tag still tells them apart in
  Langfuse; no other guard is added.
- **No multiple-comparison correction**: the three tests are reported side
  by side as evidence, not combined into a decision.
- **Split.** The spec is large (a runner flag, two pure modules, a judge
  command, a viewer page, a validation command, a statistics command). A
  split would be wiser: **(a)** repeats + `paired` over the code checks,
  noise and §16's verdicts (no model cost, no labels), then **(b)** the
  pairwise judge, `view-pairs`, validation and section 4. (a) is useful on
  its own and stands without (b). The spec is kept whole so the owner can
  choose; a split would cut B4-B14 and B18.4 into the second intent.
