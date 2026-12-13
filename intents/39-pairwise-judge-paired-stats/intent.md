<!-- generated-by: product-advice-agent/intent@0.3.0 -->
# §39 — Pairwise judging and paired statistics for two eval runs

**Type:** feature
**Originator:** the owner, 2026-12-13: "/intent could we add pairwise
judging, paired stats"
**Source:** §16 (the one-mode judge, `evals/judge.py` / `judging.py`), §17
(eval runs on changes, `evals/baseline.py` `compare`), `REVIEW-POLICY.md` →
"Eval runs" ("A single run is noisy")

## Problem

Two eval runs can only be compared case by case on a pass/fail status, and
the comparison says nothing about how sure it is.

- **Better or worse is invisible inside a status.** `advisor-analysis
  compare` lists the cases that flipped PASS↔FAIL against
  `evals/baseline.json`, and the baseline keeps only that status per case
  (`baseline_from`: `cases: {id: status}`). Two answers that both PASS the
  code checks, one clear and one rambling or off-target, count the same.
  §8's checks never read the wording ("Wording is not judged"), and §16's
  judge reads one answer at a time for one failure mode (`judge-no-fit`).
  Nothing asks "which of these two answers is better for this customer".
- **A flip list is not evidence of a difference.** Runs of the same content
  vary (the same 15 cases on Ollama passed 6, then 9: §17's problem
  statement), so the policy re-runs a flipped case once and calls it a
  regression only if it fails again. That is a rule of thumb: there is no
  paired test over the cases, no measure of how much each case varies on
  its own, and no way to say "prompt B beats prompt A" with a number the
  owner can trust, whether the signal is the code checks, §16's verdicts or
  a preference.
- **Only branch vs baseline is supported.** The owner cannot put two
  arbitrary runs side by side (two models, two prompts, Ollama vs
  Anthropic) beyond diffing statuses by hand.

## Outcome

- **A pairwise judge over any two run reports.** For each case both reports
  answered, an Anthropic judge (as §16: structured output, strict parsing)
  reads the question, each side's tool results and answer, and returns A,
  B or tie with a one-line reason. Order bias is controlled (the spec says
  how, e.g. each pair judged in both orders). The result is a committed or
  local report naming both runs, the judge model and the prompt hash.
- **Paired statistics in the comparison.** For two runs (or two sets of
  repeated runs) on the same cases, a command reports, with counts:
  - code-check pass/fail: the discordant cases and an exact paired test
    (McNemar or the spec's choice) on them;
  - §16 judge verdicts, the same way, for the cases it judges;
  - pairwise preferences: wins, losses, ties, a sign test and an interval
    on the win rate;
  - with repeats per case: each case's pass rate per side, so per-case
    noise is measured rather than guessed.
- **Repeated runs exist.** `advisor-eval` can run each case N times (or
  several reports of the same content can be grouped), and the statistics
  use the repeats.
- **The judge is validated before it is trusted.** As §16 did, its
  preferences are checked against the owner's own A/B choices on a
  held-out set, with the agreement reported; the spec sets the bar.

## Constraints

- **Tool only.** This adds evidence the owner reads; `REVIEW-POLICY.md` →
  "Eval runs" is unchanged (regressions reported, never blocking, flipped
  cases re-run once), and nothing in `deliver`, `check:intent` or `/review`
  requires it.
- **Cost and autonomy.** The judge is Anthropic (paid) and runs only when
  the owner runs it; repeated `advisor-eval` runs default to the local
  Ollama. No model call in `verify` or the suite (`tests/conftest.py`
  blocks sockets); the judge is faked in tests.
- **Boundaries.** The statistics and the pairwise prompt building and
  parsing are pure (core, like `baseline.py` and `judge.py`); files, the
  client and the clock are I/O. `anthropic` stays in
  `models/anthropic_model.py`; no Langfuse score is written.
- **Data.** Synthetic conversations only. Run reports stay gitignored in
  `evals/runs/`; the committed baseline keeps its format unless the spec
  decides otherwise (it does not hold answers, so pairing against it needs
  its source report on disk).
- **No new dependency** without a plan line; exact binomial / McNemar tests
  are small enough to write by hand.
- **Out of scope:** changing the eval-run rule or the baseline workflow,
  pairwise judging inside `advisor-eval` itself, Langfuse experiments,
  prompt fixes the judge points to, more failure-mode judges.

## Type-specific questions

### Feature
- **Users:** the owner, comparing a branch with `main`, two models or two
  prompts.
- **What exists today:** `advisor-analysis compare` (status flips against
  `evals/baseline.json`), `advisor-eval --only` for re-running flipped
  cases, §16's single-answer judge and its validation
  (`evals/judge/validation.md`: "not trusted", 9 judged), run reports
  holding each case's answer, turns and tool results.
- **Open design questions:**
  1. Order bias: judge each pair in both orders, randomise, or both; what
     a disagreement between the two orders counts as (tie?).
  2. The judge's criterion: one overall "better for this customer", or a
     rubric (fit to the request, honesty about no match, conciseness).
     Whether it sees the code checks' result.
  3. Which cases are judged: all shared cases, only those where both
     sides pass the code checks, or the owner's choice.
  4. Repeats: an `advisor-eval --repeat N` that writes one report with N
     answers per case, or N reports grouped by their content hashes; how
     the pairwise judge uses repeats (all pairs, or one per repeat).
  5. The statistics: exact McNemar vs a sign test, the interval (Wilson,
     Clopper–Pearson, bootstrap), the significance level, and what is said
     when the counts are too small to test.
  6. Validating the pairwise judge: how the owner records A/B choices (the
     §9 viewer, §10's queue, a file), how many, and the bar.
  7. Where results live: a pairwise report in `evals/judgements/` or
     `evals/pairwise/`, committed or not; the command names.
  8. Mixed content: what is warned when the two reports differ in cases,
     prompt or catalogue hashes (as `compare` warns today), and when the
     comparison is refused.

## Assumptions I made

- It is a **feature**: a new judge prompt and call path, a statistics
  module, a repeat mode and a validation step, with design questions for a
  spec.
- From the owner's answers: any two run reports; paired stats over the
  code checks, pairwise preferences, repeats per case and §16's verdicts;
  tool only, no policy change; the judge is Anthropic as in §16.
- One intent, not two (judging and stats), because the stats are what make
  the preferences readable; the spec may split it if it grows.
- The owner labels some A/B pairs to validate the judge, as §16 did with
  pass/fail labels.
- `review_tier` is left to the path table: the judge prompt is an eval
  prompt (`src/advisor/evals/prompts/`), not one the product ships, and no
  Langfuse score is written. If `models/anthropic_model.py` has to change,
  that change owes a live check.
