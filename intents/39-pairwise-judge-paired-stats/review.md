<!-- generated-by: product-advice-agent/review@0.2.0 -->
# §39 review — Pairwise judging and paired statistics for two eval runs

verdict: rework
tier: reviewed
reviewed-commit: 97887ce
main: d72126d
round: 1
sampled: no
run: auto
live-check: owed

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The three deviations are documented in Progress and change no behaviour: `paired_command.py` holds the I/O, and `analysis.py` keeps the subparsers and a thin dispatch; `judge.side_text` was split out of `conversation`, and its output is byte-identical to main; `baseline.source_warnings` was planned and gives the same `compare` output. The extra behaviours are small and documented: `--only` with an unknown id exits 2; a label whose answers changed is skipped. |
| 2 | Type check | pass (PASS, feature) |
| 3 | Behaviour against the spec | findings (3, all LOW). B1-B21 and AC1-AC11 are met in the code. AC12 is the owner's manual check. No eval run is owed. |
| 4 | Tests prove the behaviour | findings (4 surviving mutants out of 110) |
| 5 | Conventions | pass. `anthropic` is imported only in `models/anthropic_model.py`, and fasthtml/starlette/uvicorn only in `evals/view.py` and `chat.py`. The new pure modules load no SDK, web framework or tracing. Model calls are faked, and the socket block holds. |
| 6 | Numbers in prose | findings (1) |
| 7 | Documentation | pass. README documents `--repeat`, `paired`, `judge-pair`, `view-pairs`, `judge-pair-validate` and `evals/pairwise/`. CLAUDE.md names the new modules and commands. `REVIEW-POLICY.md` is unchanged. |
| 8 | Guardrails and hygiene | pass. ruff, format and mypy are clean. No dependency change (pyproject.toml and uv.lock untouched). The only key in the diff is the test placeholder `sk-ant-test-key`, the existing pattern. Report text and answers on the pair page are HTML-escaped (a `<script>` answer and an `<img>` case id were probed). Nothing reaches a shell or eval. |
| 9 | Repository-specific footguns | pass (the list is empty) |

## Type check
```
> node scripts/check-intent.mjs
type-check: PASS (intent 39, feature)
  note:  21 file(s), 3785 line(s) changed outside intents/.
exit: 0
```

## Findings
- **HIGH** `src/advisor/evals/paired.py:278`: mutant M24 survived. Changing `0 < r[0] < r[1]` to `0 <= r[0] < r[1]` passes the full suite, so B18.2's "rate strictly between 0 and 1" is not proven: a case that failed in every repeat (0/3) would be listed as noise. Needs rework: in `tests/test_analysis_paired.py`, add to the noise test a repeated side with one case at 0/N and one at N/N, and assert that neither is listed and that the "passed in some repeats only" count leaves them out.
- **MEDIUM** `src/advisor/evals/pairwise.py:250`: mutant P14 survived. Dropping the b stem from `display_order`'s hash input (`f"{case_id}\x00{a}"`) passes. B11 says the order is fixed by "a hash of the case id and the two report stems", and `test_display_order_is_stable_and_uses_both_stems` varies only the a stem. Needs rework: add the same assertion with the b stem varied (`display_order("case", "ra", f"r{i}")` differs from the original for some i).
- **MEDIUM** `src/advisor/evals/judge.py:54`: mutant G1 survived. Changing `conversation`'s blank line (`\n\n` to `\n`) between the question and `side_text` passes. No test pins §16's conversation text exactly, so this refactor of shipped §16 code, and any later edit to it, can silently change what the §16 judge sees. The refactor was checked by hand to be byte-identical to main for six input shapes. Needs rework: add a test that pins `judge.conversation(...)` to the exact expected string (main's output) for one case with a search, rows and an answer.
- **LOW** `src/advisor/evals/paired.py:199`: mutant M19 survived. Dropping `or not used` passes. With a trusted `validation.md` and no judgements files, the label then says "advisory (the validation was of a different prompt)" instead of "advisory (no prompt hash to match the validation against)". It stays advisory either way; only the reason changes. Needs rework: add a trust-label case with a trusted validation file and no judgements, asserting the "no prompt hash" reason.
- **LOW** `intents/39-pairwise-judge-paired-stats/plan.md:365`: the Progress says "1304 passed … (was 1156 before step 1; +148)". main d72126d collects **1135** tests and HEAD 1304, so the change adds **169**, not 148. Needs rework: correct the numbers in the Progress entry (below the Progress marker).
- **LOW** `src/advisor/evals/paired.py:357`: the missing-pair hint reads "run advisor-analysis judge-pair a1 b1", giving report stems; `judge-pair` takes file paths, so the command fails as printed. Worth a look: print the paths, or `evals/runs/<stem>.json`.
- **LOW** `src/advisor/evals/paired_command.py:173`: when `--out` cannot be written, the command exits 2 after it has already printed. B15 says "always exits 0 when it printed, 2 on bad input"; an unwritable `--out` can be read as bad input. Worth a look.
- **LOW** `src/advisor/evals/paired.py:43`: `format_p` rounds half to even, so AC8's 0.0625 prints `0.062`, where a reader may expect `0.063`. The exact fraction is tested and Progress discloses it. Worth a look.
- **LOW** `src/advisor/evals/pairwise_judging.py:194`: per B10, a rerun with `--only x` rewrites `<a>__<b>.jsonl` with only x and drops every other case's judgement. This is what the spec asks for, but it is a trap when re-judging one case. Worth a look (README could say so).

## Not checked
- **The real Anthropic judge.** `judge-pair` and `judge-pair-validate` have never run against it. Unverified: that the API accepts `PAIR_SCHEMA` (string `enum`, `additionalProperties: false`) through `output_config.format`; that the replies parse with `parse_pair`; that the prompt yields sensible, order-consistent preferences. All tests use a fake. This bears on rule 3.
- **`view-pairs` in a real browser.** Not run under uvicorn: the buttons, the note field, the Next/Previous flow, and blinding as a person sees it. The inherited §9 hotkey script is inert on this page (no `label-form`); read, not exercised.
- **`advisor-eval --repeat N` on a real model** (Ollama), including the `repeat:<k>` and `run:<stamp>` tags in a real Langfuse. The tests use a recording tracer.
- **AC12 (the owner's manual check):** two configurations with `--repeat 3`, `judge-pair`, at least 30 labels, `judge-pair-validate`, the committed `evals/pairwise/validation.md`, and `paired` with all four sections. Nothing under `evals/pairwise/` exists yet.
- **Mutation scope.** 110 mutants, one per changed behavioural line judged meaningful. Not mutated: purely textual header lines, the `say(...)` output plumbing, the `read_text`/`read_optional` error branches, and mutants judged equivalent: `sign_test`'s `n == 0` branch, `p < LEVEL` vs `<=` (a dyadic p never equals 1/20), `re.sub` vs `str.replace`, and `judge_values`' bool filter.
- **What each mutant ran.** `uv run pytest -x -q` (the full product suite). Not the kit tests (node, which read no Python) nor ruff/mypy.
- **Edge cases not reviewed:** two reports with the same stem in different directories (judgements keyed by stem would collide); repeats in one side with different `--only` selections.

## Live check
- owed: rule 3. The first three Not-checked items are runtime behaviour only a live run can show: model output on real input through the Anthropic structured-output API, the `view-pairs` UI, and `repeat:<k>` tags in Langfuse. No rule-1 path is touched (`src/advisor/evals/prompts/` is not `src/advisor/prompts/`). §16 and §9, the judge and viewer precedents, were live-checked.
- steps (in the worktree `C:/Users/eric/src/product-advice-agent-wt/39-pairwise-judge-paired-stats`, Ollama running, `ANTHROPIC_API_KEY` in `.env`; the paid part costs cents):
  1. `uv run advisor-eval --repeat 2 --only gps-watch,nc-headphones-under-200`: per-repeat PASS/FAIL lines, two `report:` lines naming `evals/runs/<group>-ollama-r1.json` and `-r2.json`, and a final `<p>/<t> passed over 2 repeats`. In Langfuse (if the `LANGFUSE_*` variables are set), the traces carry `repeat:1` and `repeat:2`.
  2. The same command again with `--model <another local model>` (or `--provider anthropic`) for side B.
  3. `uv run advisor-analysis judge-pair evals/runs/<A-r1>.json evals/runs/<B-r1>.json`: first line `N model call(s) to make` (2 per judged case), then `A|B|TIE <case>: <one-sentence reason>` lines, no `ERROR` from a schema rejection or parse error; `evals/pairwise/<A-r1>__<B-r1>.jsonl` written with two `orders` per case.
  4. `uv run advisor-analysis view-pairs evals/runs/<A-r1>.json evals/runs/<B-r1>.json`, open the printed http://127.0.0.1 address, pick 1, 2 or tie on two cases with a note: the page never names the reports, models or statuses, the "1" side varies across cases, and `evals/pairwise/labels/<A-r1>__<B-r1>.jsonl` gains one line per save with `choice` a/b/tie.
  5. `uv run advisor-analysis judge-pair-validate`: `evals/pairwise/validation.md` written with the 3x3 table and "**Verdict: not trusted.**" (fewer than 30 pairs).
  6. `uv run advisor-analysis paired --a evals/runs/<A-r1>.json evals/runs/<A-r2>.json --b evals/runs/<B-r1>.json evals/runs/<B-r2>.json`: four sections in order, noise measured per side, a "no judgements file … (run advisor-analysis judge on it)" line in section 3, and in section 4 pair 1 read and pair 2 named "no pairwise file".
- you should see: as listed under each step. Any schema rejection, unparsed reply, or report named on the page is a defect.

## Eval run
- not owed (no listed path). `uv run advisor-analysis owes-run --base main` printed "not owed (no listed path changed)", exit 0. The diff touches `evals/run.py`, `analysis.py`, `view.py`, `baseline.py`, `judge.py` and new modules, none in `EVAL_PATHS`.

## Verified myself vs. taken on trust
**Verified myself** (reviewer agent, in the worktree at 97887ce; `git status --short` clean before and after):
- `git rev-parse HEAD`: 97887ce; merge-base with main d72126d; no push.
- `npm run verify`: exit 0. Kit 500/500, ruff clean, 269 files formatted, mypy clean (38 files), pytest 1304 passed.
- `npm run check:intent`: PASS (above).
- `uv run advisor-analysis owes-run --base main`: not owed.
- `npm run sdlc:scan -- --sample-due auto --exclude 39`: "sampled: yes"; not applied, the verdict is rework.
- `--repeat 1` byte-identical to main's `run.py` (extracted with `git show main:`) for three fake scripts (all pass, one fail, unreachable first case): exit codes, stdout, stderr, report names and bytes equal.
- `judge.conversation` equal to main's for six shapes; `compare` equal over 81 source-field and hash-form combinations.
- Hand maths: Wilson 8/10 = 0.490..0.943, 7/8 = 0.529..0.978; sign test 10/1 → 22/1024, 10/8 → 0.109, 7 of 8 → 0.070, 8/8 → 0.008, 7/7 → 0.016, 5/0 → 1/16, 6/0 → 1/32. All match code and tests.
- Boundary grep of provider, web and tracing imports under `src`: only `chat.py`, `evals/view.py`, `models/anthropic_model.py`, `models/ollama_model.py`, `tracing.py`.
- Escaping probe with `TestClient` against `make_pairs_app`.
- Mutation testing: 110 mutants, 106 killed, 4 survived (M24, P14, G1, M19 above). Each restored from a byte backup, never `git checkout`.
  - Killed, by file: `paired.py` M1, M2, M4-M10, M12-M18, M20-M23, M25-M37; `pairwise.py` P1, P2, P4-P13, P15-P26; `pairwise_judging.py` J1-J7, J9-J13, J15-J20; `paired_command.py` C1-C8; `run.py` R1-R3, R5-R13; `view.py` V1-V6; `analysis.py` A1-A3; `baseline.py` B1, B2. Each with the first failing test named in the reviewer's report (e.g. M27 by `test_section_4_reverse_file_is_read_with_the_sides_swapped`, P11 by `test_position_bias_is_a_consistent_flagged_tie_never_a_preference`, R8 by `test_repeat_3_writes_three_reports_with_group_index_and_own_started`).

**Coordinator, re-run** (worktree at 97887ce):
- `npm run verify`: exit 0; kit `tests 500 / pass 500 / fail 0`, "All checks passed!", "269 files already formatted", mypy "Success: no issues found in 38 source files", "1304 passed in 23.44s". Matches.
- `npm run check:intent`: `type-check: PASS (intent 39, feature)`, 21 files, 3785 lines. Matches.
- Surviving mutants, each applied once, full `uv run pytest -x -q`, restored by copy with a byte comparison: M24 survived (1304 passed), P14 survived (1304 passed), G1 survived (1304 passed), M19 survived (1304 passed). Matches. `git status --short` clean after.
- `uv run pytest --collect-only -q` on main d72126d: 1135 tests collected. Matches the LOW Progress finding.

**Taken on trust:**
- that the kit tests are unaffected by the Python mutants (not re-run per mutant);
- the implementer's statement that its intermediate per-step verifies were green (only the final state was checked);
- the git history order of the step commits as described.

**Tier:** Attested by paths; `review_tier` empty and type feature raise nothing; this run's HIGH finding (M24) raises it to Reviewed (policy input 3).
