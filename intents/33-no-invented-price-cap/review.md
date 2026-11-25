<!-- generated-by: product-advice-agent/review@0.2.0 -->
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
