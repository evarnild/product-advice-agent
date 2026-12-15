<!-- generated-by: product-advice-agent/intent@0.3.0 -->
# §40 — Fix §39's open review items in paired and judge-pair

**Type:** fix
**Originator:** review findings ("Worth a look", §39 round 5), with the owner choosing which to fix
**Source:** `intents/39-pairwise-judge-paired-stats/review.md` (round 5 → Findings)

## Problem

§39 shipped with six small faults that its review left open. Four make the
tool say something wrong or break §39's own spec. Two follow the spec, but
the owner judges that behaviour wrong:

1. **Wrong command in the hint.** When `advisor-analysis paired` finds no
   pairwise file, it says `run advisor-analysis judge-pair <a> <b>` using
   report *stems* (`src/advisor/evals/paired.py:357`). But `judge-pair`
   takes report *paths*, so the printed command doesn't work.
2. **`--out` exits 2 after printing.** When the `--out` file can't be
   written, `paired` has already printed the full text, then exits 2
   (`src/advisor/evals/paired_command.py:173`). §39 B15 says it "always
   exits 0 when it printed".
3. **Wrong error for a side whose reports differ.** `run_paired` calls
   `pair_cases` before `side_check` (`paired_command.py:155`). When a side's
   reports differ in `provider`, `model` or a hash *and* the sides share no
   case, it exits 2 with "the two sides share no case". B21 says it should
   name the field that differs and the reports.
4. **Wrong skip reason for a half-named labels file.** In
   `judge-pair-validate`, a labels file named `__b.jsonl` or `a__.jsonl` is
   meant to be skipped as "the name is not <a>__<b>.jsonl". No test pins
   that: §39's mutant J13 (dropping the empty-stem check at
   `pairwise_judging.py:258`) survives, and then the file is skipped as
   "report .json is not in <runs>".
5. **p values round half to even.** `format_p` prints p = 0.0625 as
   `0.062` (`paired.py:43`). 0.0625 is the exact p for some small sign
   tests, and a reader expects `0.063`.
6. **`judge-pair --only` throws away the other judged cases.**
   `judge-pair --only x` rewrites `evals/pairwise/<a>__<b>.jsonl` whole,
   keeping only case x (`pairwise_judging.py:194`; §39 B10). So re-judging
   one case loses every other case's paid judgement.

## Outcome

- `paired`'s missing-pair hint prints a `judge-pair` command, with the
  report paths, that runs as printed.
- With an unwritable `--out`, `paired` prints nothing to stdout, reports
  the write error on stderr and exits 2. Whenever it prints the text, it
  exits 0.
- A side whose reports differ makes `paired` exit 2 naming the field and
  the reports, whether or not the sides share a case.
- `judge-pair-validate` skips `__b.jsonl` and `a__.jsonl` with the reason
  "the name is not <a>__<b>.jsonl", and a test pins it (J13 is killed).
- `format_p` rounds half up, exactly on the `Fraction`: 0.0625 prints
  `0.063`. Values that aren't ties are unchanged.
- `judge-pair --only <ids>` replaces only those cases' lines in an existing
  pair file and keeps every other line as it was. Without `--only`, the
  file is still rewritten whole.

## Constraints

- The intent is the spec (fix type). Items 5 and 6 change §39's spec:
  B10's "rewritten whole on a rerun" becomes "rewritten whole without
  `--only`; with `--only`, only the listed cases' lines are replaced". The
  rounding of the p value is also new. §39's `spec.md` is not edited (it is
  merged and closed). The README sections for `paired` and `judge-pair`
  are updated to match.
- Model calls are faked in tests. The fix makes no paid run, and the tests
  need no `ANTHROPIC_API_KEY`.
- Code stays inside the §39 modules (`paired.py`, `paired_command.py`,
  `pairwise_judging.py`, and `pairwise.py` if the merge needs it) and their
  tests. No new dependency. Nothing changes in the agent, the shipped
  prompt or a rule-1 live-check path.
- `paired` still calls no model. `judge-pair`'s calls, prompt and schema
  are unchanged.
- Out of scope: T4 (the `.strip()` on the prompt line, which only a
  hand-edited trailing space would show). The equivalent mutants P15, P24
  and J15 are also out of scope.

## Type-specific questions

### Fix
- **What broke:** see Problem 1-6. Observed is the current behaviour, and
  expected is the matching Outcome bullet.
- **Since when:** §39, merged as 25763e2. All six lines came in with it.
- **Impact:** only the owner, running the eval tools by hand. No user of
  the agent sees anything, and no data leaks.
  - Item 6 can cost money: re-judging one case means paying to re-judge the
    rest.
  - Items 1 and 3 send the owner after the wrong fix.
  - Item 2 can make a script that reads the exit code treat a printed
    result as a failure.
- **Reproduction:**
  1. `uv run advisor-analysis paired --a evals/runs/A.json --b evals/runs/B.json`
     with no `evals/pairwise/A__B.jsonl` prints `run advisor-analysis
     judge-pair A B`. Running that exits 2, because `A` is not a file.
  2. The same command with `--out` pointing into a read-only directory
     prints the text, then exits 2.
  3. `--a` with two reports of different models, and `--b` with reports
     sharing no case id with them, gives "the two sides share no case"
     instead of "model differs".
  4. The labels file `evals/pairwise/labels/__b.jsonl` with mutant J13
     applied: the skip reason names a missing report.
  5. `format_p(Fraction(1, 16))` returns `"0.062"`.
  6. `judge-pair A.json B.json` judges cases x and y. Then
     `judge-pair A.json B.json --only x` leaves the pair file with x only.
- **The tests that will fail first:**
  - `tests/test_analysis_paired.py`:
    - the hint line contains the report paths as given;
    - an unwritable `--out` gives empty stdout and exit 2;
    - a mixed side with no shared case names the field.
  - `tests/test_analysis_judge_pair_validate.py`: `__b.jsonl` beside
    `nodash.jsonl` (line 234) gets the name reason.
  - The `format_p` test file (`tests/test_paired*.py`): `Fraction(1, 16)` →
    `"0.063"`.
  - `tests/test_analysis_judge_pair.py`: after a full run and an `--only x`
    run, the pair file still holds y's line unchanged and x's new line.

## Assumptions I made

- **Item 1:** the hint names the report paths exactly as the user passed
  them to `--a` / `--b`, not `evals/runs/<stem>.json`.
- **Item 2:** the owner chose to write first, then print: the `--out` file
  is written before anything is printed.
- **Item 5:** half up means away from zero for p ≥ 0, computed on the
  `Fraction`, not on a float. Only exact ties move.
- **Item 6:** these details of the merge are mine, for the plan to confirm:
  - lines are keyed by `case_id`;
  - kept lines stay where they were, and new cases are appended in the
    order of report a;
  - the run prints how many lines it kept and how many it replaced.

  Kept lines may carry another `model` or `prompt_sha256`. `paired`'s
  trust label already reads every prompt hash in the file, so a mixed file
  shows as such rather than as trusted.
- `follows_up: 39`: every fault came in with §39's change.
- Review tier: left to the path table. No "by meaning" path is touched
  (`src/advisor/evals/prompts/` is not changed).
