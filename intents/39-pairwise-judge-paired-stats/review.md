<!-- generated-by: product-advice-agent/review@0.2.0 -->
# §39 review — Pairwise judging and paired statistics for two eval runs

verdict: rework
tier: reviewed
reviewed-commit: 9a90267
main: d72126d
round: 3
sampled: no
run: auto
live-check: owed

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. `git diff cf1e926 9a90267 -- src/` is empty. The rework 8c5dfca adds one assertion in `tests/test_analysis_judge_pair_validate.py` (lines 113-115) and a Progress entry below the marker; 9a90267 only bumps `auto_round: 3`. Round 1's reading holds. |
| 2 | Type check | pass. The only error is the owed live check, the owner's to clear (output below). |
| 3 | Behaviour against the spec | pass. src/ unchanged since round 1; round 1's B1-B21 and AC1-AC11 reading carries over. AC12 is the owner's manual check. No eval run is owed. |
| 4 | Tests prove the behaviour | findings (1). M19b is killed. A new survivor, T3, on `paired.py:201`; T4 (`.strip()`) survives, Worth a look; P15 still equivalent. |
| 5 | Conventions | pass. The new assertion is pure. |
| 6 | Numbers in prose | pass. Progress: 1135 before step 1, +169; the rework adds an assertion, not a test, so 1305 at 9a90267. |
| 7 | Documentation | pass. README.md and CLAUDE.md unchanged since round 2. |
| 8 | Guardrails and hygiene | pass. ruff, format, mypy clean; no dependency change; no secret. |
| 9 | Repository-specific footguns | pass (the list is empty) |

## Type check
```
> node scripts/check-intent.mjs
type-check: FAIL (intent 39, feature)
  error: A live check is owed and not recorded. Do the steps in intents/39-pairwise-judge-paired-stats/review.md → ## Live check, then set live_checked: <date> in intents/39-pairwise-judge-paired-stats/metadata.yml.
  note:  22 file(s), 3814 line(s) changed outside intents/.
exit: 1
```
The only error is the live check round 1 set as owed: the owner's to clear, not a rework finding (`/review` step 1's exception).

## Findings

### Round 3
- **MEDIUM** `src/advisor/evals/paired.py:201`: mutant T3 survived. `if used != {recorded[0]}:` → `if not used & {recorded[0]}:` passes the full suite (1305 passed). `paired_command.py:136-143` and `:146-154` collect a *set* of `prompt_sha256` over every judgements or pairwise file of both sides, so mixed hashes arise when reports were judged before and after a prompt edit. B20 says "judge trusted" only when the validation's prompt sha256 "equals the judgements' `prompt_sha256`"; the code is right ("advisory (the validation was of a different prompt)"), but no test pins it, and the mutant would show an untrusted judge as trusted whenever any one hash matches. Needs rework: in `tests/test_analysis_judge_pair_validate.py::test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label`, add `assert paired.trust_label(text, ["HASH", "OTHER"]) == "advisory (the validation was of a different prompt)"`.
- **LOW** `src/advisor/evals/paired.py:197`: mutant T4 survived. Dropping `.strip()` from `line[len(_PROMPT_LINE) :].strip()` passes; `splitlines()` already drops `\r`, so files `validation_markdown` writes behave the same. Only a hand-edited trailing space would change the label. Worth a look.

### Round 2, resolution
- **LOW** `paired.py:199` M19b: resolved. 8c5dfca's assertion kills it (`test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label`: with no Prompt sha256 line the mutant reaches `recorded[0]` and raises IndexError).

### Worth a look (round 1, carried forward unchanged, left for the owner)
- **LOW** `src/advisor/evals/paired.py:357`: the missing-pair hint prints `judge-pair a1 b1` with report stems; `judge-pair` takes file paths. Worth a look.
- **LOW** `src/advisor/evals/paired_command.py:173`: an unwritable `--out` exits 2 after printing (B15: "always exits 0 when it printed"). Worth a look.
- **LOW** `src/advisor/evals/paired.py:43`: `format_p` rounds half to even, so 0.0625 prints `0.062`. Worth a look.
- **LOW** `src/advisor/evals/pairwise_judging.py:194`: `judge-pair --only x` rewrites `<a>__<b>.jsonl` with only x, per B10; a trap when re-judging one case. Worth a look.

## Not checked
- **The real Anthropic judge** (`judge-pair`, `judge-pair-validate`): whether the API accepts `PAIR_SCHEMA` through `output_config.format`, whether real replies parse, whether preferences are order-consistent. All tests use a fake. Rule 3.
- **`view-pairs` in a real browser** under uvicorn: buttons, note field, Next/Previous, blinding as a person sees it.
- **`advisor-eval --repeat N` on a real model**, and the `repeat:<k>` / `run:<stamp>` tags in a real Langfuse.
- **AC12**, the owner's manual check; `evals/pairwise/` does not exist yet.
- **Mutation scope this round:** 8 mutants, all on `trust_label` (paired.py 190-203) plus P15. Earlier rounds' mutants not re-run (src/ unchanged since round 1). `paired_command.py:136-154` not mutated this round (round 1's C1-C8 covered it).
- **P15** (`pairwise.py:251`, `% 2 == 0` → `== 1`) survives, judged equivalent: B11 asks for a stable hash of the case id and both stems, not a parity.
- Each mutant ran the full `uv run pytest -x -q -p no:cacheprovider`; kit tests and ruff/mypy not per mutant.
- Edge cases still not reviewed: two reports with the same stem in different directories; repeats in one side with different `--only` selections.
- **The round-3 rework itself** (the T3 assertion) is not reviewed by any round: this was the run's last round.

## Live check
- owed: rule 3. Real model output through the Anthropic structured-output API (`judge-pair`, `judge-pair-validate`), the `view-pairs` UI in a browser, and the `repeat:<k>` tags in Langfuse (Not checked, items 1-3). No rule-1 path is touched (`src/advisor/evals/prompts/` is not `src/advisor/prompts/`).
- steps (in the worktree `C:/Users/eric/src/product-advice-agent-wt/39-pairwise-judge-paired-stats`, Ollama running, `ANTHROPIC_API_KEY` in `.env`; the paid part costs cents):
  1. `uv run advisor-eval --repeat 2 --only gps-watch,nc-headphones-under-200`: per-repeat PASS/FAIL lines, two `report:` lines naming `evals/runs/<group>-ollama-r1.json` and `-r2.json` with the same `<group>`, last line `<p>/<t> passed over 2 repeats`. With the `LANGFUSE_*` variables set, the traces carry `repeat:1` / `repeat:2` and `run:<stamp>`.
  2. The same command with `--model <another local model>` (or `--provider anthropic`) for side B; its group stamp differs from A's.
  3. `uv run advisor-analysis judge-pair evals/runs/<A-r1>.json evals/runs/<B-r1>.json` (paths, not stems): first line `N model call(s) to make` (2 per judged case), then `A|B|TIE <case>: <one-sentence reason>` lines, no `ERROR` from a schema rejection or parse failure; `evals/pairwise/<A-r1>__<B-r1>.jsonl` written with two `orders` per case.
  4. `uv run advisor-analysis view-pairs evals/runs/<A-r1>.json evals/runs/<B-r1>.json`: prints `serving http://127.0.0.1:5209 (choices: evals/pairwise/labels/<A>__<B>.jsonl); Ctrl+C stops it` (`--port N` changes it). Open it and pick 1, 2 or tie on both cases with a note: the page never names the reports, models or PASS/FAIL statuses; the side shown as "1" can differ between cases; the labels file gains one line per save with `choice` a, b or tie.
  5. `uv run advisor-analysis judge-pair-validate`: writes `evals/pairwise/validation.md` with the 3x3 table and a line beginning "**Verdict: not trusted.**" with the reasons (fewer than 30 pairs).
  6. `uv run advisor-analysis paired --a evals/runs/<A-r1>.json evals/runs/<A-r2>.json --b evals/runs/<B-r1>.json evals/runs/<B-r2>.json`: four sections in order (code checks, noise, judge-no-fit verdicts, pairwise), noise measured per side, section 3 a "no judgements file … (run advisor-analysis judge on it)" line, section 4 the r1 pair read and the r2 pair named "no pairwise file".
- you should see: as listed under each step. A schema rejection, an unparsed reply, a report or model named on the page, or a crash is a defect: leave `live_checked:` empty and send the change back.

## Eval run
- not owed (no listed path). `uv run advisor-analysis owes-run --base main` printed "not owed (no listed path changed)", exit 0, at 9a90267.

## Verified myself vs. taken on trust
**Verified myself** (reviewer agent, worktree at 9a90267; `git status --short` empty before and after):
- HEAD 9a90267 on `feat/39-pairwise-judge-paired-stats`; contains main d72126d (`git merge-base --is-ancestor`); not on origin (`git ls-remote` empty); `status: in-review`.
- `git diff --stat cf1e926 9a90267`: metadata.yml, plan.md (+7 Progress lines), review.md, the test (+3); `-- src/` empty.
- `npm run verify`: exit 0; "All checks passed!", "270 files already formatted", mypy clean (38 files), "1305 passed in 23.19s". `npm run test:kit`: 500/500.
- `npm run check:intent`: FAIL with only the owed-live-check error, 22 files, 3814 lines, exit 1.
- `uv run advisor-analysis owes-run --base main`: not owed.
- `npm run sdlc:scan -- --sample-due auto --exclude 39`: "nth attested auto change = 12, every 3, sampled: yes"; not applied (verdict rework).
- Live-check steps re-checked against the code: `analysis.py:76-77`, `:122`, `:359`; `pairwise_judging.py:171`; `run.py:312`, `:357-358`, `:416`; `paired.py:317`, `:356`; `pairwise.py:395`; both case ids in `evals/cases.jsonl`.
- Mutants (8, byte replace with a count of 1 asserted, full suite, restored by copy with a byte check):

| Mutant | Target (src/advisor/evals/) | Change | Result | Killing test |
| --- | --- | --- | --- | --- |
| M19b | paired.py:199 | `if not recorded or not used:` → `if not used:` | killed | `test_analysis_judge_pair_validate.py::test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label` |
| M19 | paired.py:199 | → `if not recorded:` | killed | same test |
| T1 | paired.py:196 | verdict check inverted | killed | same test |
| T2 | paired.py:191 | `"advisory (no validation file)"` → `"judge trusted"` | killed | `test_analysis_paired.py::test_section_3_trust_label[missing-…]` |
| T3 | paired.py:201 | `if used != {recorded[0]}:` → `if not used & {recorded[0]}:` | **survived** | none (MEDIUM finding) |
| T4 | paired.py:197 | `.strip()` dropped | survived | none (Worth a look) |
| T5 | paired.py:203 | `"judge trusted"` → `"advisory (x)"` | killed | `test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label` |
| P15 | pairwise.py:251 | `% 2 == 0` → `== 1` | survived | none (equivalent) |

**Coordinator, re-run** (worktree at 9a90267):
- `npm run verify`: exit 0; kit `tests 500 / pass 500 / fail 0`, "All checks passed!", "270 files already formatted", "Success: no issues found in 38 source files", "1305 passed in 25.70s". Matches.
- `npm run check:intent`: FAIL, only "A live check is owed and not recorded", 22 files, 3814 lines, exit 1. Matches.
- Mutants, each applied once, full `uv run pytest -x -q`, restored by copy with a byte check: T3 survived (1305 passed); T4 survived (1305 passed); M19b killed by `test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label`; P15 survived (1305 passed). All match. `git status --short` clean after.

**Taken on trust:**
- Earlier rounds' killed mutants (not re-run; src/ unchanged since round 1).
- Round 1's spec reading and its escaping, boundary and `--repeat 1` byte-identity probes.
- That the kit tests are unaffected by the Python mutants.

**Tier:** Attested by paths; round 1's HIGH finding (M24) raised it to Reviewed (policy input 3), not lowered.

# Round 2 (history)

# §39 review — Pairwise judging and paired statistics for two eval runs

verdict: rework
tier: reviewed
reviewed-commit: cf1e926
main: d72126d
round: 2
sampled: no
run: auto
live-check: owed

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The rework (589f141) changes only tests and the Progress entry below its marker; `git diff 97887ce cf1e926 -- src/` is empty. cf1e926 only bumps `auto_round: 2`. Round 1's reading holds. |
| 2 | Type check | pass. The only error is the owed live check, the owner's to clear (output below). |
| 3 | Behaviour against the spec | pass. No src change since round 1, so round 1's B1-B21 and AC1-AC11 reading carries over. AC12 is the owner's manual check. No eval run is owed. |
| 4 | Tests prove the behaviour | findings (1). All four round-1 survivors are killed. One new survivor on M19's line (M19b). |
| 5 | Conventions | pass. Unchanged; the new tests use fakes only. |
| 6 | Numbers in prose | pass. Progress says 1135 before step 1 and +169; 1304 + 1 new test = 1305 at HEAD. |
| 7 | Documentation | pass. Unchanged since round 1. |
| 8 | Guardrails and hygiene | pass. ruff, format, mypy clean; no dependency change; no secrets in the new tests. |
| 9 | Repository-specific footguns | pass (the list is empty) |

## Type check
```
> node scripts/check-intent.mjs
type-check: FAIL (intent 39, feature)
  error: A live check is owed and not recorded. Do the steps in intents/39-pairwise-judge-paired-stats/review.md → ## Live check, then set live_checked: <date> in intents/39-pairwise-judge-paired-stats/metadata.yml.
  note:  22 file(s), 3811 line(s) changed outside intents/.
exit: 1
```
The only error is the live check round 1 set as owed: the owner's to clear, not a rework finding (`/review` step 1's exception).

## Findings

### Round 2
- **LOW** `src/advisor/evals/paired.py:199`: mutant M19b survived. `if not recorded or not used:` → `if not used:` passes (1305 passed). The `not recorded` half guards `recorded[0]` on line 201: a `validation.md` with "**Verdict: trusted.**" but no "- Prompt sha256: " line, with judgements present, makes the mutant raise IndexError from `trust_label` (called at `paired_command.py:144` and `:154`); unmutated, the label is "advisory (no prompt hash to match the validation against)". Only a hand-edited validation file reaches it, but the guard is unproven. Needs rework: assert `paired.trust_label("**Verdict: trusted.**\n", ["HASH"]) == "advisory (no prompt hash to match the validation against)"` in `tests/test_analysis_judge_pair_validate.py` (in `test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label` or a new test).

### Round 1, resolution
- **HIGH** `paired.py:278` M24: resolved. `test_noise_only_with_repeats` has `dead` at 0/3 and asserts "1 of 12"; M24, M24b, N1, N2, N3 killed.
- **MEDIUM** `pairwise.py:250` P14: resolved; the test varies the b stem.
- **MEDIUM** `judge.py:54` G1: resolved. `test_conversation_is_pinned_to_its_exact_text` pins the text, equal to main's `judge.conversation` output; G1-G3 killed.
- **LOW** `paired.py:199` M19: resolved (the `not used` half; the other half is M19b above).
- **LOW** `plan.md:365` test count: resolved (1135 / +169).

### Worth a look (round 1, carried forward, left for the owner)
- **LOW** `src/advisor/evals/paired.py:357`: the missing-pair hint prints `judge-pair a1 b1` with report stems; `judge-pair` takes file paths, so it fails as printed. Worth a look.
- **LOW** `src/advisor/evals/paired_command.py:173`: an unwritable `--out` exits 2 after printing (B15: "always exits 0 when it printed"). Worth a look.
- **LOW** `src/advisor/evals/paired.py:43`: `format_p` rounds half to even, so 0.0625 prints `0.062`. Worth a look.
- **LOW** `src/advisor/evals/pairwise_judging.py:194`: `judge-pair --only x` rewrites `<a>__<b>.jsonl` with only x, per B10; a trap when re-judging one case. Worth a look (README could say so).

## Not checked
- **The real Anthropic judge** (`judge-pair`, `judge-pair-validate`): whether the API accepts `PAIR_SCHEMA` through `output_config.format`, whether real replies parse, whether preferences are order-consistent. All tests use a fake. Rule 3.
- **`view-pairs` in a real browser** under uvicorn: buttons, note field, Next/Previous, blinding as a person sees it.
- **`advisor-eval --repeat N` on a real model**, and the `repeat:<k>` / `run:<stamp>` tags in a real Langfuse.
- **AC12**, the owner's manual check; `evals/pairwise/` does not exist yet.
- **Mutation scope this round:** 17 mutants (the four round-1 survivors and siblings on paired.py 190/196/199/201/271/278/281, pairwise.py 250/251, judge.py 54/62/64/74). Round 1's other 106 were not re-run: src/ is unchanged.
- **P15** (`pairwise.py:251`, `digest[0] % 2 == 0` → `== 1`) survived and is judged equivalent: B11 asks for a stable hash of the case id and both stems, not a parity; flipping every order still meets it.
- Each mutant ran the full `uv run pytest -x -q -p no:cacheprovider`; kit tests and ruff/mypy not per mutant.
- Edge cases still not reviewed: two reports with the same stem in different directories; repeats in one side with different `--only` selections.

## Live check
- owed: rule 3. Real model output through the Anthropic structured-output API (`judge-pair`, `judge-pair-validate`), the `view-pairs` UI in a browser, and the `repeat:<k>` tags in Langfuse (Not checked, items 1-3). No rule-1 path is touched (`src/advisor/evals/prompts/` is not `src/advisor/prompts/`).
- steps (in the worktree `C:/Users/eric/src/product-advice-agent-wt/39-pairwise-judge-paired-stats`, Ollama running, `ANTHROPIC_API_KEY` in `.env`; the paid part costs cents):
  1. `uv run advisor-eval --repeat 2 --only gps-watch,nc-headphones-under-200`: per-repeat PASS/FAIL lines, two `report:` lines naming `evals/runs/<group>-ollama-r1.json` and `-r2.json` with the same `<group>`, last line `<p>/<t> passed over 2 repeats`. With the `LANGFUSE_*` variables set, the traces carry `repeat:1` / `repeat:2` and `run:<stamp>`.
  2. The same command with `--model <another local model>` (or `--provider anthropic`) for side B; its group stamp differs from A's.
  3. `uv run advisor-analysis judge-pair evals/runs/<A-r1>.json evals/runs/<B-r1>.json` (paths, not stems): first line `N model call(s) to make` (2 per judged case), then `A|B|TIE <case>: <one-sentence reason>` lines, no `ERROR` from a schema rejection or parse failure; `evals/pairwise/<A-r1>__<B-r1>.jsonl` written with two `orders` per case.
  4. `uv run advisor-analysis view-pairs evals/runs/<A-r1>.json evals/runs/<B-r1>.json`: prints `serving http://127.0.0.1:5209 (choices: evals/pairwise/labels/<A>__<B>.jsonl); Ctrl+C stops it` (`--port N` changes it). Open it, pick 1, 2 or tie on both cases with a note. The page never names the reports, models or PASS/FAIL statuses; the side shown as "1" can differ between cases; the labels file gains one line per save with `choice` a, b or tie.
  5. `uv run advisor-analysis judge-pair-validate`: writes `evals/pairwise/validation.md` with the 3x3 table and "**Verdict: not trusted.**" (fewer than 30 pairs).
  6. `uv run advisor-analysis paired --a evals/runs/<A-r1>.json evals/runs/<A-r2>.json --b evals/runs/<B-r1>.json evals/runs/<B-r2>.json`: four sections in order (code checks, noise, judge-no-fit verdicts, pairwise), noise measured per side, section 3 a "no judgements file … (run advisor-analysis judge on it)" line, section 4 the r1 pair read and the r2 pair named "no pairwise file".
- you should see: as listed under each step. A schema rejection, an unparsed reply, a report or model named on the page, or a crash is a defect: leave `live_checked:` empty and send the change back.

## Eval run
- not owed (no listed path). `uv run advisor-analysis owes-run --base main` printed "not owed (no listed path changed)", exit 0, at cf1e926.

## Verified myself vs. taken on trust
**Verified myself** (reviewer agent, worktree at cf1e926; `git status --short` empty before and after):
- HEAD cf1e926 on `feat/39-pairwise-judge-paired-stats`; contains main d72126d (`git merge-base --is-ancestor`); not on origin (`git ls-remote` empty).
- `git diff 97887ce cf1e926 -- src/` empty; `git diff 829d02c 589f141` read in full (four test edits, a Progress entry).
- `npm run verify`: exit 0; kit 500/500, ruff clean, 270 files formatted, mypy clean (38 files), pytest 1305 passed.
- `npm run check:intent`: FAIL with only the owed-live-check error, exit 1.
- `uv run advisor-analysis owes-run --base main`: not owed.
- `npm run sdlc:scan -- --sample-due auto --exclude 39`: "nth attested auto change = 12, every 3, sampled: yes"; not applied (verdict rework).
- `pytest --collect-only` on `git archive main`: 1135 tests.
- G1 pin equal to main's `judge.conversation` output (`git show main:src/advisor/evals/judge.py`).
- Probe: `paired.trust_label("# v\n\n**Verdict: trusted.**\n", ["HASH"])` → "advisory (no prompt hash to match the validation against)".
- Live-check steps checked against the code: `analysis.py:76-77` (`127.0.0.1`, port 5209), `:122`, `:358`, `:186-191`, `:205-224`; `run.py:188-199`, `:416-422`; both case ids exist in `evals/cases.jsonl`.
- Mutants (17, byte replace with a count of 1 asserted, full suite, restored by copy with a byte check): M24, M24b, N3, N1, N2 killed by `test_analysis_paired.py::test_noise_only_with_repeats`; P14 by `test_evals_pairwise.py::test_display_order_is_stable_and_uses_both_stems`; P14b by `test_analysis_view_pairs.py::test_the_display_order_is_stable_across_requests_and_follows_the_hash`; G1, G2, G3 by `test_judge.py::test_conversation_is_pinned_to_its_exact_text`; G4 by `test_judge.py::test_conversation_without_a_search_says_so`; M19, T1, T2 by `test_analysis_judge_pair_validate.py::test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label`; **M19b survived** (finding); P15 survived (equivalent).

**Coordinator, re-run** (worktree at cf1e926):
- `npm run verify`: exit 0; kit `tests 500 / pass 500 / fail 0`, "All checks passed!", "270 files already formatted", "Success: no issues found in 38 source files", "1305 passed in 24.86s". Matches.
- `npm run check:intent`: FAIL, only "A live check is owed and not recorded", 22 files, 3811 lines, exit 1. Matches.
- Mutants, each applied once, full `uv run pytest -x -q`, restored by copy with a byte check: M24 killed by `test_noise_only_with_repeats`; P14 killed by `test_display_order_is_stable_and_uses_both_stems`; G1 killed by `test_conversation_is_pinned_to_its_exact_text`; M19 killed by `test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label`; M19b survived (1305 passed); P15 survived (1305 passed). All match. `git status --short` clean after.

**Taken on trust:**
- Round 1's other 106 killed mutants (not re-run; src/ unchanged).
- That the kit tests are unaffected by the Python mutants.
- Round 1's spec reading and its escaping, boundary and `--repeat 1` byte-identity probes (src/ unchanged).

**Tier:** Attested by paths; round 1's HIGH finding (M24) raised it to Reviewed (policy input 3), not lowered.

# Round 1 (history)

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
