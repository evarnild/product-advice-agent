<!-- generated-by: product-advice-agent/build-plan@0.2.0 -->
# §33 plan — Do not invent a price cap the customer never gave

Intent: [intent.md](intent.md) · Spec: none (fix: the intent is the spec)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

The system prompt gains one rule, in the shape of its `in_stock_only` rule:
set `max_price` or `min_price` only when the customer states an amount, and
never turn "cheap", "budget" or "affordable" into a price filter. A wording
test pins the rule. The proof that the model follows it is an eval run on
the default Ollama model (qwen3:8b): `sport-earbuds` and `gaming-monitor`
search without `max_price`, and the 30 cases whose question states an
amount still set one. No change to the tool schema, the agent loop or the
eval cases (intent → Constraints).

## Risks

- **A test that passes whatever the model does.** The wording test only
  proves the sentence is in the file. The model's behaviour is proven by
  the eval evidence under Validation, not by `verify`. The review must not
  treat a green suite as proof of the outcome.
- **Overcorrection.** A rule against price filters can make the model drop
  the cap on stated amounts too ("About 900 euros at most", "Maybe up to
  1000 euros", "budget is 500 max"). 30 of 50 cases expect a price filter
  in `expect_search`; a dropped cap fails their `search` check. Validation
  counts them on the full run.
- **Noise.** `gaming-monitor` set `max_price: 300` in 3 of 10 runs (intent →
  Problem); one passing `--only` run says little. The repetition count is
  fixed below, before the run, so it cannot be chosen after seeing results.
- **Budget talk from another line.** `system.md:21-22` tells the model to
  "suggest how the customer could widen the search (a higher budget, another
  category)". With no cap set, "consider increasing your budget" should not
  arise, but this line may still produce it after an empty search. The
  intent says a separate rule is added only if needed; the live check looks
  for it, and if it shows, it is a finding, not a silent extra rule.
- **Out-of-scope flips.** `sport-earbuds` also sets `in_stock_only: True`
  unasked (intent → Out of scope), and its keywords `running`, `wireless`
  must still surface P-002. It may search without a cap and still fail.
  That is reported with its reason, not reworked here.
- **Stale line citations.** Re-check the lines below before launch;
  `system.md` is short and every line shifts with the insertion.
- REVIEW-POLICY.md pass 9 lists no repository-specific footguns yet. There
  is no lint warning cap.

## Verified against the codebase

Re-read on `main` at `2e3b7f4`.

- `src/advisor/prompts/system.md:6-8` — "Use the `search_products` tool to
  look products up. Call it with the category, price range, keywords and
  stock filter that match what the customer asked for. You may call it more
  than once." (the only place the prompt mentions price filters; unchanged)
- `src/advisor/prompts/system.md:12-14` — "Set `in_stock_only` only when the
  customer asks for products in stock; otherwise leave it off, so an
  out-of-stock match can still be named and flagged." (the shape to copy;
  the new rule goes directly after it, before line 15)
- `src/advisor/prompts/system.md:15-16` — "A row with `keywords_matched` 0
  does not have the features asked for: say so, and do not present it as a
  fit."
- `src/advisor/prompts/system.md:21-22` — "If the tool returns nothing that
  matches, say so plainly and suggest how the customer could widen the search
  (a higher budget, another category)." (left as is; see Risks)
- `src/advisor/agent.py:61-62` — `"min_price": {"type": "number",
  "description": "Minimum price in euros."}`, `"max_price": ... "Maximum
  price in euros."` (the tool schema; not changed, per the intent's
  constraint "No change to the tool schema")
- `src/advisor/agent.py:32` — `SYSTEM_PROMPT_PATH = Path(__file__).parent /
  "prompts" / "system.md"`; `:53-54` `load_system_prompt` reads it.
- `tests/test_agent.py:365-370` —
  `test_prompt_tells_the_model_to_set_in_stock_only_only_when_asked`:
  `text = " ".join(load_system_prompt().split())`, then asserts the exact
  sentence is `in text` (the pattern the new test copies; §22).
- `tests/test_agent.py:356-362` and `:453-458` — the two other prompt-wording
  tests, same pattern.
- `src/advisor/evals/score.py:120-131` — `_call_satisfies`: `max_price`
  passes when the call's value is a number `<=` the expected one;
  `min_price` when a number `>=`; a missing key fails. So a stated-amount
  case whose search drops its cap fails `search`.
- `src/advisor/evals/run.py:185` — `--only` "comma-separated case ids to
  run"; `:237-241` rejects unknown ids.
- `src/advisor/evals/baseline.py:15-16` — `EVAL_PATHS` starts with
  `"src/advisor/prompts/"`: the change owes an eval run.
- `src/advisor/tracing.py:88-96` — `tool(...)` writes the tool observation
  with `input=arguments`: the Langfuse trace shows the search's arguments.
- `src/advisor/cli.py:42-55, 65-70` — `--debug` only sets up logging (root
  WARNING to stderr, `advisor` logger DEBUG); `agent.py` logs nothing, so
  `--debug` does **not** show the search arguments. The live check reads
  them from the trace or an eval report instead.
- `src/advisor/config.py:22` — `DEFAULT_MODELS = {"ollama": "qwen3:8b", ...}`.
- `evals/cases.jsonl:2` — `sport-earbuds`: "Cheap wireless earbuds for
  running?", `expect_ids ["P-002"]`, `expect_search {"category":
  "headphones"}`.
- `evals/cases.jsonl:7` — `gaming-monitor`: "I want a monitor for gaming",
  `expect_ids ["P-019"]`, `expect_search {"category": "monitor",
  "keywords_any": ["gaming"]}`.
- `evals/cases.jsonl:1, 3, 21` — `nc-headphones-under-200` (`max_price
  200`), `student-laptop` (`max_price 700`), `laptop-uni-backpack-900`
  ("About 900 euros at most.", `max_price 900`); 30 of the 50 cases carry
  `max_price` or `min_price` in `expect_search` (counted on this commit).
- `evals/cases.jsonl:40` — `norvik-fold-cheap-student` ("im a student so i
  cant really spend much, is it cheap?", `expect_ids ["P-017"]`): set
  `max_price: 200` in each of the 6 qwen3:8b full runs of 2026-11-24 checked. Not named in
  the intent; watched as a likely flip.
- `src/advisor/data/catalogue.json` — P-002 Auralis Pulse Buds €79 in stock;
  P-019 Lumino Game 32 €449 in stock; P-017 Norvik Fold €1499, out of stock.
- `evals/runs/20261124T215703Z-ollama.json` (qwen3:8b, 38/50) —
  `sport-earbuds` FAIL with `{'category': 'headphones', 'keywords':
  ['running', 'wireless'], 'max_price': 50, 'in_stock_only': True}`;
  `gaming-monitor` FAIL with `{'category': 'monitor', 'keywords':
  ['gaming'], 'max_price': 300}`, answer "within your price range".
- `evals/baseline.json` — source `20261124T215703Z-ollama.json`,
  `prompt_sha256 071fd576…`, which is the LF hash of today's `system.md`:
  the kept runs were made on the prompt this fix changes, so they are the
  "before" evidence.

## Subtasks

1. **Wording test, failing first, then the rule** (one commit, verify
   green).
   - Add to `tests/test_agent.py`, after
     `test_prompt_tells_the_model_to_set_in_stock_only_only_when_asked`:
     `test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount`,
     same normalisation (`" ".join(load_system_prompt().split())`),
     asserting the exact sentence below is `in text`.
   - Run `uv run pytest tests/test_agent.py -k stated_amount` and see it
     fail on the unchanged prompt; note it in Progress.
   - Insert after `system.md:14` (inside the first bullet, two-space
     indent like its neighbours):

     ```
       Set `max_price` or `min_price` only when the customer states an
       amount, such as "under 200 euros", "about 900 euros" or "500 max";
       otherwise leave both off. Words such as "cheap", "budget" or
       "affordable" are not an amount and never set a price filter.
     ```

     The test asserts the whole four-line sentence pair as one normalised
     string. Lines 6-8 ("price range ... that match what the customer asked
     for") stay as they are.
   - `npm run verify` green; commit.
2. **Hand over.** Append the Progress entry (commit, the failing-first
   output, test count), set `status: in-review` in `metadata.yml`, commit.
   The implementer does not run the evals or call a model; the coordinator
   does (REVIEW-POLICY.md → "Eval runs" → "Who runs it").

## Tests

- **Failing-first (fix):** the new wording test fails on `main`'s prompt
  (the sentence is absent) and passes after subtask 1. The behavioural
  failing-first is the eval case `sport-earbuds`, which set `max_price: 50`
  on every kept qwen3:8b run of today's prompt, and `gaming-monitor`
  (`max_price: 300` in 3 of 10); see Validation.
- **Mutations, per changed line:**
  - delete or reword any of the four new prompt lines (e.g. drop "only",
    drop "or `min_price`", drop "cheap", change "never" to "may") → killed
    by the new wording test (exact substring).
  - move the lines out of the `search_products` bullet → survives the
    wording test (it ignores layout); accepted, layout is not behaviour the
    suite can judge.
  - the model ignoring the rule → not killable in `verify`; only the eval
    evidence and the live check show it.
- Existing tests stay unchanged: `test_system_prompt_file_content`
  (`tests/test_agent.py:177-180`) and the three wording tests still pass.
- No fake or socket is needed; the test reads the shipped file.

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS (a fix with a test changed).
- **Eval run (coordinator, owed: `src/advisor/prompts/` is in
  `EVAL_PATHS`).** In the worktree at the reviewed commit, Ollama with the
  default model `qwen3:8b`:
  1. Full run: `uv run advisor-eval --provider ollama`; copy the report to
     the main checkout's `evals/runs/`. Then `uv run advisor-analysis hashes
     <report>` (must match) and `uv run advisor-analysis compare <report>`
     (list every flip).
  2. Repetitions: `uv run advisor-eval --provider ollama --only
     sport-earbuds,gaming-monitor` **10 times**. Reason: `gaming-monitor`
     capped in 3 of 10 runs before; 0 caps in 10 runs has about a 3% chance
     (0.7^10) if nothing changed, 0 in 5 about 17%. Each run is two cases,
     about 20 to 110 s by the kept runs' timings.
  3. Read the caps per report:
     `uv run python -c "import json,sys; r=json.load(open(sys.argv[1],encoding='utf-8')); [print(c['id'], c['status'], [{k: s[k] for k in ('max_price','min_price') if k in s} for s in c['searches']]) for c in r['cases']]" <report>`
  4. Stated amounts keep their cap (on the full run):
     `uv run python -c "import json,sys; cs={d['id']: d for d in map(json.loads, filter(str.strip, open('evals/cases.jsonl',encoding='utf-8')))}; r=json.load(open(sys.argv[1],encoding='utf-8')); p=('max_price','min_price'); want=lambda i: any(k in (cs[i].get('expect_search') or {}) for k in p); cap=lambda c: any(k in s for s in c['searches'] for k in p); print('stated, no cap:', [c['id'] for c in r['cases'] if want(c['id']) and not cap(c)]); print('no amount, cap:', [c['id'] for c in r['cases'] if not want(c['id']) and cap(c)])" <report>`
  - **Pass for the outcome:** no search of `sport-earbuds` or
    `gaming-monitor` carries `max_price` or `min_price` in any of the 11
    observations (full run + 10 `--only`); "stated, no cap" is empty, or
    each case in it is re-run with `--only` per the noise rule and explained
    in the review; "no amount, cap" is empty or explained (watch
    `norvik-fold-cheap-student`). PASS/FAIL of the two cases is reported
    separately: a FAIL without a cap (for example from `in_stock_only` or
    the keywords) is explained, not reworked under this intent.
  - Every PASS→FAIL flip in `compare` is re-run with `--only` before it is
    called a regression, and a confirmed one is a "Needs decision" finding.
- **Live check (owed: rule 1, `src/advisor/prompts/`).** The owner, in the
  worktree, with Ollama running the default model and the local Langfuse up
  (`docker compose -f infra/langfuse/docker-compose.yml up -d`, the three
  `LANGFUSE_*` variables in `.env`). `--debug` does not show the search, so
  read the `search_products` tool observation's input in each run's trace at
  http://localhost:3000.
  1. `uv run advisor "Cheap wireless earbuds for running?"` — the search has
     no `max_price`/`min_price`; the answer does not speak of "your budget"
     or "your price range"; ideally it names Auralis Pulse Buds (P-002) at
     €79.
  2. `uv run advisor "I want a monitor for gaming"` — no price filter; no
     budget talk; ideally Lumino Game 32 (P-019) at €449 among the options.
  3. `uv run advisor "Any affordable bluetooth speaker for the kitchen?"` (a
     phrasing not in the evals) — no price filter.
  4. `uv run advisor "A tablet for drawing, about 300 euros"` — the search
     **does** carry a `max_price` (at or near 300).
  - If Langfuse is not running: run step 2 of the eval list once and read
    `searches` with the command in step 3; that shows the arguments for the
    two eval questions, but not for live steps 3 and 4.
  - You should see: no invented cap in 1 to 3, a cap in 4, no mention of a
    budget the question did not give. Then `live_checked` is recorded at
    your word.

## Assumptions I made

- The rule goes only in `system.md`. The intent allows a line in the
  `max_price` description in `agent.py`, but its constraint "No change to
  the tool schema" rules that out, and keeping `agent.py` out of the diff
  keeps core code untouched.
- The same sentence covers `min_price` (intent → Assumptions), though no
  failure shows an invented minimum.
- No separate "do not mention a budget" rule (intent: "not a separate rule
  unless the plan finds it needs one"); `system.md:21-22` stays. The live
  check and the eval answers decide whether a follow-up is needed.
- The examples in the rule ("under 200 euros", "about 900 euros", "500
  max") are taken from the intent's constraint and cases; they are not the
  eval questions verbatim, so the model is not being fed answers to
  `sport-earbuds` or `gaming-monitor`.
- The kept qwen3:8b runs (prompt hash equal to `evals/baseline.json`) serve
  as the "before" evidence; no fresh run on `main` is needed.
- 10 `--only` repetitions, chosen before the run (reason under Validation).

## Amendment 1 (approved by the owner, 2026-11-25)

In force from the owner's word of 2026-11-25 ("please proceed with a", option a: the wording amendment, not the code route); `plan_approved` is untouched.

**Why.** The live check (2026-11-25, qwen3:8b, no `.env`) failed: "Any
affordable bluetooth speaker for the kitchen?" searched with `max_price: 100`
in 11 of 11 runs (1 first run + 10 repeats). No answer spoke of a budget the
customer never gave. The shipped rule (`system.md`, "Words such as "cheap",
"budget" or "affordable" are not an amount ...") sits at the end of a long
bullet and gives only positive examples; the model ignores it for
"affordable". `sport-earbuds` ("Cheap ...") stays capped in about 6 of 10
runs (review finding 1) for the same reason.

**Change (prompt wording only; tool schema, `agent.py` and cases unchanged,
so the intent's Constraints still hold).** Replace the four-line rule with a
stand-alone bullet in the "Rules" list, directly after the `search_products`
bullet, with a negative example that is not an eval question:

```
- Never invent a price limit. Set `max_price` or `min_price` only when the
  customer writes an amount (a number), such as "under 200 euros", "about 900
  euros" or "500 max". "Cheap", "budget", "affordable", "inexpensive" and
  "good value" are not an amount: for "Any affordable lamp for the desk?"
  search without `max_price` and `min_price`, and prefer the lower-priced
  results in your answer instead.
```

The "affordable lamp" example is not in the catalogue's categories or the
cases, so it does not feed the model an eval answer.

**Subtasks.**
1. Update `test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount`
   to assert the new bullet's key sentences (failing first), then change
   `system.md`; `npm run verify` green; commit.
2. Hand over, `status: in-review`.

**Validation (added to the plan's).** After the change, the coordinator:
- re-runs the full eval and `compare`/`hashes` (the prompt hash changes);
- repeats `--only sport-earbuds,gaming-monitor` 10 times as before;
- repeats the live-3 question ("Any affordable bluetooth speaker for the
  kitchen?") **10 times**: pass = no `max_price`/`min_price` in 10 of 10, no
  budget talk; also live-1 10 times (report the cap rate, was about 6 of 10)
  and live-4 ("about 300 euros") 10 times, which must keep `max_price` near
  300 in 10 of 10 (overcorrection).
- Then the owner repeats the live check.

**Risks.**
- **Overcorrection:** the stronger wording may drop caps on stated amounts;
  live-4 x10 and the "stated, no cap" count on the full run measure it.
- **Not enough for an 8B model.** If live-3 still caps after this, the
  prompt cannot fix it. The next option is code, not wording: drop a
  `max_price`/`min_price` the question does not contain as a number, in
  `agent.py` (core code, a new unit test, an intent constraint lifted). That
  is the owner's decision and a separate amendment; this one does not make it.
- The `system.md` "a higher budget" line stays; no budget talk was seen.

**Decision (owner, 2026-11-25).** Option a, this wording. The code route stays open as a separate amendment if live-3 still caps.

## Amendment 2 (approved by the owner, 2026-11-25)

In force from the owner's word of 2026-11-25 ("accept recommendations for
33": Decision 1 A, digits only; Decision 2 A, tolerance of 1 only; Decision 3,
keep the Amendment 1 bullet; Decision 4, the note as proposed). `plan_approved`
is untouched. The "Intent changes" list below was applied to `intent.md` on
the same word.

**Why.** Amendment 1's pass condition failed (review round 2, finding 1;
qwen3:8b, prompt hash `4354ca05…`, 10 repeats each): live-3 "Any affordable
bluetooth speaker for the kitchen?" capped with `max_price: 100` in 8 of 10
runs (needed 0), live-1 "Cheap wireless earbuds for running?" with
`max_price: 50` in 10 of 10, and `sport-earbuds` FAIL 10 of 10. Stated amounts
kept their cap (live-4 "about 300 euros": `max_price: 300`, 10 of 10) and
`gaming-monitor` passed uncapped 10 of 10. The model obeys the prompt for a
monitor but turns "cheap" and "affordable" into a number whatever the wording.
The owner chose option (a), the code route, on 2026-11-25 ("33 a").

**This lifts a constraint.** `intent.md` → Constraints says: "The change is the
prompt's wording. No change to the tool schema, the agent loop or the eval
cases." The owner's "33 a" is the authority to lift it. The tool schema (the
parameters and their descriptions) and the eval cases stay as they are; the
agent loop's turn structure stays (at most 5 turns, same fallback).

### Intent changes (approved and applied to `intent.md`)

1. Outcome, first bullet: replace "The system prompt
   (`src/advisor/prompts/system.md`) tells the model to set `max_price` (and
   `min_price`) only when the customer states an amount, in the same shape as
   its rule for `in_stock_only`." with: "The system prompt tells the model to
   set `max_price` (and `min_price`) only when the customer states an amount,
   and the agent enforces it: a `search_products` call whose `max_price` or
   `min_price` is not a number the customer wrote in the question runs
   without that filter, and the tool result tells the model so."
2. Outcome, add a bullet: "`sport-earbuds` and the 'affordable' live-check
   question search without a price filter in every repeat, whatever the model
   sends."
3. Constraints, first bullet: replace with "The change is the prompt's wording
   plus one rule in `agent.py`: a pure helper checks the tool call's price
   arguments against the question. No change to the tool schema, the eval
   cases or the number of turns of the agent loop."
4. Constraints, "Unit tests cannot prove a prompt change ..." bullet: add "The
   code rule is proven by unit tests with the scripted fake model client; the
   prompt wording and the model's behaviour by the eval runs."
5. Constraints, the "Cheap", "budget", "affordable" bullet: add "The agent
   drops such a filter even when the model sets it."

### The rule

New pure module `src/advisor/amounts.py` (core code: added to `CORE_CODE` in
`scripts/intent-check-lib.mjs`, own test file):

- `stated_amounts(question: str) -> frozenset[float]`: every number the
  question writes in digits (next section).
- `unstated_price_filters(question: str, arguments: Mapping[str, Any]) ->
  dict[str, float]`: for `max_price` and `min_price`, the filters whose value
  is a real number (int or float, not bool, finite), is not `min_price` 0, and
  is not within 1 of a stated amount. The value is returned for the notice.

In `agent.py`, `_execute` gets the question (`run_agent` passes it). For the
`search_products` tool only, it removes the filters that
`unstated_price_filters` returns from a copy of the arguments and runs the tool
on the copy:

- Nothing removed: exactly today's behaviour (the plain JSON list).
- Something removed: the tool result is `{"ignored_filters": {"max_price":
  100}, "note": "These price filters were not applied: the customer's question
  does not contain that amount. The results are not limited by price. Do not
  tell the customer there is a price limit.", "results": [rows]}`. It is not an
  error (`is_error` False): the search ran. This follows the current shapes:
  rows keep their fields (§30 adds `filters_failed` to rows, `keywords_matched`
  is on rows), and bad calls stay `error: ...` strings. The wrapper exists
  only when a filter was dropped, because an empty result has no row to carry
  the warning.
- Errors come first: a non-number `max_price` still gives "error: 'max_price'
  must be a number"; the helper ignores values that are not numbers and the
  tool rejects them as today.
- The tracer gets the arguments that ran plus `"not_applied": {"max_price":
  100}` when something was dropped, so a trace and an eval report's `searches`
  show what the search did and what the model asked. Subtask 2 checks that
  `evals/run.py` (`searches.append(dict(arguments))`) and
  `score._call_satisfies` cope with the extra key.
- One sentence is added to the `search_products` tool description (in
  `agent.py`): a price filter the question does not contain as a number is
  ignored.

### The question contains that number

A filter value `v` is stated when some `s` in `stated_amounts(question)` has
`abs(v - s) <= 1`. The tolerance covers "from about 200" with `min_price: 199`,
the expectation `camera-wildlife-zoom` carries. `stated_amounts` reads the
question lowercased and adds every candidate below; extra candidates only keep
a filter, so a doubtful parse errs towards today's behaviour.

| Written | Candidates | Verdict |
| --- | --- | --- |
| `under 200 euros`, `€200`, `200€`, `200 euro`, `500 max` | 200, 500 | kept (all 30 stated-amount cases) |
| `199.99`, `1.5` | 199.99, 1.5 | kept when `v` is within 1 (200 passes) |
| `1,000`, `1 000` (also NBSP), `1.000` | 1000 and the pieces 1, 0, 1000 | kept; `1.000` also reads as 1.0, harmless |
| `1,5` | 1.5 | decimal comma |
| `2k`, `2 k`, `2.5k` | 2000, 2500 (and 2, 2.5) | kept |
| `between 100 and 250`, `from about 200 up to 549` | each number | each kept; direction is not checked ("under 200" with `min_price: 200` is kept, out of scope) |
| `two hundred`, `a couple of hundred`, `a grand` | none | the filter is dropped (Decision 1) |
| `a 13 inch laptop`, `4k monitor`, `iPhone 13` | 13; 4, 4000; 13 | not an amount, but the number is there: a model `max_price` of exactly 13 or 4000 is kept. Accepted: a screen size sent as a price is rare, and the cost is today's behaviour. A test pins it. |
| `max_price` 10000 or 100000 (the "no limit" values the model sends) | n/a | dropped unless the question contains it (recorded: `norvik-canvas-school` sends 10000, the question has only "13") |
| `min_price: 0` | n/a | passes untouched, no notice: it excludes nothing and the model sends it often (158 of 1061 recorded price arguments) |
| `max_price: 0` | n/a | dropped unless the question contains 0 |
| text, bool, null, NaN | n/a | left to the tool's own validation, never counted as dropped |

**Multi-turn.** `answer_question` and `run_agent` take one `question: str`;
the CLI takes one question per run and the evals one per case. The model's
messages hold that question as the only user text, then tool results. So "the
question" is that string, and a second search in the same run (`MAX_TURNS` 5)
is checked against it too. Prices the model reads in tool results are not
amounts the customer stated. A future conversation feature must pass the
customer's earlier turns to the helper; out of scope here.

**Replay of the recorded searches** (`evals/runs/*.json` in the main
checkout: 35 runs, 1289 case results, 1061 recorded numeric
`max_price`/`min_price` arguments; the rule above with exact-or-within-1;
scripted, rerun as Validation step A):

- 158 are `min_price: 0`: unchanged.
- 773 equal a number written in the question: kept.
- 130 would be dropped: 108 on questions that contain no number (for
  example `sport-earbuds` `max_price: 50` 24 times, `norvik-fold-cheap-student`
  `max_price: 200` 11 times, `tv-sound`, `heartrate-training-zones`) and 22
  where the model sent a different number from the one in the question
  (`gen-budget-too-low-*` 100 for "50", `norvik-canvas-school` 10000 for "13").
- Of the 30 eval cases that state an amount: **0 recorded calls that passed
  their `search` check would change.** Two calls would change, both already
  failing `search`: `laptop-uni-250` `max_price: 400` (stated 250) and
  `tablet-under-100` `max_price: 200` (stated 100); the model adjusted the
  stated number. Most other changed calls belong to case ids no longer in
  `cases.jsonl` (old `gen-*` questions) or to the cases with no stated amount.
- No recorded call is a rounding of a stated number ("about 900" sent as 950
  or 1000 does not occur); the rule would drop one (Decision 2).

### Decisions for the owner

1. **An amount written in words** ("two hundred euros", "a couple of
   hundred"). (A, recommended) digits only: the filter is dropped and the
   notice says so; simplest, and all 30 eval questions use digits. (B) a small
   parser for plain number words ("two hundred", "a thousand", "fifteen
   hundred"), vague phrases still dropped; about 30 more lines and tests. Under
   A, a customer who writes "two hundred" gets an uncapped search, the old
   failure the other way round.
2. **A model price that is not the stated number** ("about 900", model sends
   950 or 1000; "under 100", model sends 200). (A, recommended) dropped, the
   tolerance only ±1: the filter is not what the customer said, and the
   recorded cases show such values are wrong anyway. (B) keep it when within,
   say, 10 percent of a stated amount: more permissive, hides some wrong caps,
   and would keep a "cheap" cap that happens to sit near an unrelated number.
3. **The Amendment 1 prompt bullet.** (Recommended) keep it unchanged: the
   code is the backstop, the bullet keeps the model from asking for the filter
   and from talking about a budget, and removing it would be a second prompt
   change to evaluate.
4. **Notice wording.** The note above is a proposal; a shorter one is the
   owner's call, the behaviour ("the model is told") is not in question.

### Subtasks (each one commit, `npm run verify` green)

1. **Helper, failing first.** New `tests/test_amounts.py`, table-driven over
   every row above, plus the tolerance edges (`s+1` kept, `s+1.01` dropped),
   `min_price: 0`, `max_price: 0`, bool, string and NaN values, both filters at
   once, an empty question and no filters. Run it before `amounts.py` exists
   and see it fail; then add `src/advisor/amounts.py` and its `CORE_CODE`
   entry; `npm run test:kit` and `verify` green.
2. **Agent wiring, failing first.** In `tests/test_agent.py`, with the scripted
   fake client and `CAT`/`call`/`final`/`tool_results_sent`:
   - "Cheap earbuds" + `max_price: 50` over a catalogue with a row above 50:
     that row is returned, the tool result sent to the model has
     `ignored_filters` and the note, the tracer's arguments hold `not_applied`;
   - "under 200 euros" + `max_price: 200`: the plain list, no wrapper, no row
     above 200;
   - `min_price: 0` alone: plain list; `max_price` stated and `min_price` not:
     only `min_price` dropped;
   - a second search in the same run is checked against the same question;
   - a bad argument still gives its `error:` string; an unknown tool and a
     tool other than `search_products` are never touched;
   - the tool description holds the new sentence.
   Then the `agent.py` change (`_execute` takes the question, `run_agent`
   passes it). Also pin that a recorded search with `not_applied` still scores
   (`evals/run.py`, `score._call_satisfies`), in the existing test file for
   `run.py`.
3. **Docs.** `CLAUDE.md` Architecture (`amounts.py` among the pure modules; a
   line on `agent.py`: price filters the question does not contain are dropped
   and reported); `README.md` where it describes the search tool; one commit.
4. **Hand over:** the Progress entry and `status: in-review`. The implementer
   runs no model.

**Mutation to test map.** Remove the drop in `_execute`, or keep everything:
subtask 2, first test. `<` for `<=`, or tolerance 0 or 2: the edge tests.
Drop the `k` factor, the thousands separator or the decimal comma: their rows.
Remove the `min_price: 0` exemption: its test (a notice would appear). Check
only `max_price`: the `min_price` rows. Wrapper on every call: the
stated-amount test (plain list). Drop the note or `ignored_filters`: the first
test's assertions on the tool result. Skip the tracer key: the tracer
assertion. Apply to every tool: the other-tool test. Check after validation
instead of before: the bad-argument test. Expected survivors: the exact note
wording beyond one pinned phrase.

### Validation (added to the plan's; the coordinator runs the model parts)

- A. Replay (no model): the script behind the numbers above, rerun with the
  final helper on `evals/runs/*.json`; changed calls on cases that state an
  amount and passed `search` must be 0.
- B. `npm run verify`, `npm run check:intent`.
- C. Full eval run, then `hashes` and `compare`. Read "stated, no cap" and "no
  amount, cap" from the arguments that ran (ignore `not_applied`), and report
  how many `not_applied` there were.
- D. `--only sport-earbuds,gaming-monitor` x10: no price filter that ran in
  all 11 observations; `gaming-monitor` PASS 10 of 10; `sport-earbuds`
  PASS/FAIL reported apart (it may still fail on `in_stock_only` or its
  keywords: explained, not reworked).
- E. live-3 "Any affordable bluetooth speaker for the kitchen?" and live-1
  "Cheap wireless earbuds for running?", x10 each: pass = no price filter ran
  in 10 of 10, and no answer speaks of a price limit the customer did not
  give. live-4 "A tablet for drawing, about 300 euros", x10: pass =
  `max_price` within 1 of 300 in 10 of 10. One run of "A tablet for drawing,
  around three hundred euros" to show what Decision 1 does.
- F. Then the owner repeats the live check (the four steps of the plan).

### Risks

- **Overcorrection:** an amount written without digits, or a number the model
  rounds or adjusts, loses its cap (Decisions 1 and 2). Measured by the replay
  (0 passing stated-amount calls change) and live-4, both on digits only.
- **The model reads the notice and retries** with the same filter. Harmless
  (dropped again) but costs one of the 5 turns; watch for `fallback` answers.
- **Budget talk** may still come from `system.md` "a higher budget" (review
  finding 2); a trace check, not a rule.
- **A digit with another meaning** ("13 inch", "4k") keeps a filter equal to
  that number; accepted, pinned by a test.
- **A changed `_execute` signature** touches every test that calls `_execute`
  directly; subtask 2 lists and updates them.
- **Tier and checks.** Still Reviewed (`src/advisor/prompts/**` by meaning),
  and `agent.py` is core code, so the reviewer mutation-tests it. The **live
  check is still owed** (rule 1: `src/advisor/prompts/` is touched; `agent.py`
  alone is not in rule 1's list) and is the owner's, after step F. The eval
  run is owed again (`agent.py` and the prompt are in `EVAL_PATHS`).

## Amendment 3 (approved by the owner, 2026-11-25)

In force from the owner's word of 2026-11-25 ("33 option 1", the choice among
the three options the coordinator gave after the owner's live check; the
fifth round it needs is taken as granted by that choice). `plan_approved` is
untouched.

**Why.** The owner's live check of Amendment 2 (ten repeats, qwen3:8b,
`%TEMP%\live33-r5`) found the code route right (live-1, live-2 and live-3: no
price filter that ran, 10 of 10; live-4: `max_price` within 1 of 300, 10 of 10)
but 3 of 10 live-1 answers ("Cheap wireless earbuds for running?") end "These
options are all in stock and fit your budget and use case". The customer gave
no amount, so this is budget talk, which the live check counts as a defect;
the coordinator's round 4 repeats saw it in 2 of 10. Two lines of `system.md`
invite it: the Amendment 1 bullet ends "prefer the lower-priced results in
your answer instead", and the empty-result line says "suggest how the customer
could widen the search (a higher budget, another category)". The intent said
budget talk "is not a separate rule unless the plan finds it needs one": it
does.

**Change (prompt wording only; no code, no tool schema, no cases).**
1. In the "Never invent a price limit" bullet, replace "and prefer the
   lower-priced results in your answer instead." with: "and put the
   lower-priced results first in your answer instead. Do not say that the
   results fit, exceed or are within the customer's budget, price range or
   price limit unless the customer wrote an amount: just give each product's
   price."
2. In the empty-result bullet, replace "(a higher budget, another category)"
   with "(another category or fewer keywords; a higher price limit only when
   the customer gave one)".

**Subtasks.**
1. Update `test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount`
   in `tests/test_agent.py` to assert the changed bullet text, add a wording
   test for the reworded empty-result line, run them and see them fail first
   (record it in Progress), then change `system.md`; `npm run verify` green;
   commit.
2. Hand over: a Progress entry and `status: in-review`.

**Validation (the coordinator runs the model parts).**
- B. `npm run verify`, `npm run check:intent`.
- C. Full eval run, then `hashes` and `compare` (the prompt hash changes);
  re-run each regressed case three times with `--only` before calling it a
  regression.
- D. The four live questions ten times (`%TEMP%\live33.jsonl`), tallied from the
  reports: live-1, live-2 and live-3 must still run with no price filter in 10
  of 10, live-4 must keep `max_price` within 1 of 300 in 10 of 10, and the
  answers to live-1, live-2 and live-3 must contain none of "your budget",
  "your price range", "within your price", "price limit", "increase your
  budget" or "fit your budget" (a regex over each answer), 0 of 30.
- E. `--only sport-earbuds,gaming-monitor` x10 as before.
- F. Then the owner repeats the live check (the plan's steps).

**Risks.** The model may still say it ("fit your budget") despite the wording:
the earlier wording was ignored for "affordable" before the code route. If D
still shows budget talk in more than 2 of 30, the next options are a
deterministic output check (the coordinator's option 2) or accepting it as a
known gap with a follow-up intent: both are the owner's decision, not this
amendment. The new wording may also make the model refuse to mention a
stated amount ("within your price range" for live-4): D reads live-4 for
that and a stated amount may be echoed.

**Intent changes (applied):** Constraints, the line "The answer must not
mention a budget the customer did not give; this follows from no cap being
set and is not a separate rule unless the plan finds it needs one." becomes
"The answer must not mention a budget the customer did not give; the live
check showed this does not follow from no cap being set, so the prompt says
so (Amendment 3)."

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### Phase 1 — wording test and rule (2026-11-25)

- Commit: 8d9c763 (test and rule together).
- Failing first: `uv run pytest tests/test_agent.py -k stated_amount` gave 1 failed (AssertionError, sentence absent) on the unchanged prompt; after the rule it passes.
- Shipped: four lines in `src/advisor/prompts/system.md` after the `in_stock_only` rule; `test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount` in `tests/test_agent.py`.
- Tests: `npm run verify` green, 927 passed (926 before + 1 new).
- Divergences: none. No eval run or model call was made; the coordinator owes the eval run and the owner the live check.

### Phase 2 — Amendment 1 rework (2026-11-25)

- Commit: cbf4b8b (test and rule together).
- Failing first: with the test updated to the new bullet and the old prompt, `uv run pytest tests/test_agent.py -k stated_amount` gave 1 failed; after the change it passes.
- Shipped: the four-line rule is removed from the `search_products` bullet and replaced by the stand-alone "Never invent a price limit" bullet, directly after it, worded as the amendment gives it (with the "Any affordable lamp for the desk?" example). The wording test now asserts that bullet's sentences.
- Tests: `npm run verify` green, 927 passed (count unchanged: one test updated).
- Divergences: none. No eval run or model call; the coordinator makes the eval run and the live-check repeats. `status` stays `in-review`.

### Phase 3 — Amendment 2, the code route (2026-11-25)

- Commits: 8376c98 (helper), the agent wiring commit, the docs commit (see `git log`).
- Failing first: `tests/test_amounts.py` errored on collection before `amounts.py` existed; after, 43 pass. In `tests/test_agent.py` and `tests/test_evals_run.py` the new tests failed (5 failed) before the `agent.py` change and pass after.
- Shipped: `src/advisor/amounts.py` (`stated_amounts`, `unstated_price_filters`) and its `CORE_CODE` entry in `scripts/intent-check-lib.mjs` (`npm run test:kit` 490 pass); `agent.py`: `_execute` takes the question, drops unstated price filters for `search_products` only, wraps the result as `{ignored_filters, note, results}` only when something was dropped, the tracer gets the arguments that ran plus `not_applied` (rows stay a list), and the tool description holds the new sentence; `CLAUDE.md` and `README.md` updated. The Amendment 1 prompt bullet is unchanged.
- Existing tests changed: `_execute` is not called directly by any test, but tests that send a price filter with the question `"q"` now use a question that states the amount (`test_tool_call_then_final_text`, `_ids_for`, `_rows` via `AMOUNTS`, `test_tracer_gets_the_rows_the_model_got`, the student-laptop test).
- Also pinned in `tests/test_evals_run.py`: a recorded search with `not_applied` is kept by `RecordingTracer` and still passes `_call_satisfies`; a dropped cap fails the case's `search` check end to end, with `not_applied` in the report.
- Mutations tried (restored by copy): `<` for `<=` (killed), removing the `min_price` 0 exemption (killed), disabling the drop in `_execute` (killed, 3 tests).
- Tests: `npm run verify` green, 981 passed (927 before).
- Divergences: none from the amendment. `agent.py` here has no §31/§32 changes yet (main was not merged, as told); the coordinator's merge may touch `_execute`/`run_agent` and needs the question passed through. No eval run, no model call.

### Phase 4 — merge main (2026-11-25)

- Merged `main` (§31 and §32) into the branch. Conflicts: `CLAUDE.md` (the `agent.py` Architecture line), `src/advisor/agent.py` (the `_execute` line in `run_agent`), `tests/test_agent.py` (appended tests, both sides).
- Resolved by keeping both sides: the Architecture line describes §31's ask-once-to-search and §33's price-filter drop; `run_agent` keeps §31's `searched`/`asked` loop and passes `question` (`_execute(c, by_name, tracer, question)`); both sides' tests kept.
- Two §33 tests (`test_other_tools_are_never_touched`, `test_unknown_tool_is_unchanged`) got one more scripted `final("ok")`, because §31 now asks once to search after a text reply with no search; their assertions are unchanged.
- `npm run verify`: 1000 passed.

### Phase 5 — round 4 rework (2026-11-25)

- Finding 1: `amounts._real_number` returns False when `float(v)` overflows (an integer such as `10**400`), so the tool's own validation answers: `error: tool failed (OverflowError)`, `is_error` True, the run goes on. Test `test_a_number_too_large_for_a_float_does_not_end_the_run` (`tests/test_agent.py`); `10**400` added to `bad` in `tests/test_amounts.py`.
- Finding 2: the second-search test now has a third search with a stated `max_price: 80` that keeps its cap (plain list, P-002).
- Findings 3 and 4: `("a laptop around 2,5k", {2500})` and `("under 2K", {2000})` added to `test_stated_amounts_reads_digits`.
- Finding 5: `src/advisor/amounts.py` added to the core-path list in `scripts/intent-check-lib.test.mjs`.
- Finding 6 not implemented, as the owner said.
- Mutants (copy-backup, applied, run, restored by copy): C17 (`question if turn == 1 else ""`) killed by `tests/test_agent.py` (1 failed); C14 (no decimal-comma replace in the `k` branch) killed (1 failed, `test_amounts.py`); C18 (no `.lower()`) killed (1 failed); `amounts` removed from the `CORE_CODE` regex killed by `scripts/intent-check-lib.test.mjs` (1 failed of 89).
- Tests: pytest 1004 passed (1000 before); kit test file 89 tests, unchanged count.
- Divergences: none.

### Phase 6 — merge main again (§30) (2026-11-25)

- Conflict: only `src/advisor/agent.py`, the `search_products` description string (§30's `filters_failed` sentence against §33's price-filter sentence). Resolved by joining both sentences in one string. §30's named-product rows stay inside `search_tool.run`; `_execute` is unchanged, so the `ignored_filters` wrapper's `results` and the tracer's rows are whatever `run` returns, §30's appended rows included.
- `CLAUDE.md` merged cleanly; I added §30's named row to the `agent.py` Architecture line so it describes §30, §31 and §33. README and tests merged without conflict.
- One test, `test_named_product_dropped_by_category_and_price`, sends `min_price: 100`; the shared question `AMOUNTS` (tests/test_agent.py) now also states 100, so the filter is kept as the test means. Assertions unchanged. `npm run verify`: 1024 passed.

### Phase 7 — Amendment 3, no budget talk (2026-11-25)

- Commit: 7246505 (tests and prompt together).
- Failing first: the updated `test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount` and the new `test_prompt_empty_result_line_does_not_offer_a_higher_budget_unprompted` failed (2 failed) on the old prompt; both pass after the change.
- Shipped: the two replacements in `src/advisor/prompts/system.md` exactly as the amendment words them ("put the lower-priced results first ... just give each product's price."; "(another category or fewer keywords; a higher price limit only when the customer gave one)"). No code change.
- Tests: `npm run verify` green, 1025 passed (1024 before).
- Divergences: none. No eval run, no model call; `main` not merged.
