<!-- generated-by: product-advice-agent/review@0.2.0 -->
# §37 review — A very simple chat UI with multi-turn conversation

verdict: escalate
tier: reviewed
reviewed-commit: ab06751
main: 71cc0c7
round: 2
sampled: no
run: auto
live-check: owed

Round 2 reviews the rework of round 1 (`git diff 2466684 ab06751`) and the
whole branch. All 9 round-1 findings are resolved or carried as "Worth a
look". No finding needs rework or a decision. The eval regressions were
accepted by the owner ("accept regressions").

Tier: Reviewed. `metadata.yml` sets `review_tier: reviewed`. The diff also
touches `REVIEW-POLICY.md`, `scripts/intent-check-lib.mjs` and
`src/advisor/chat.py` (Reviewed by meaning since Amendment 1). The owner reads
the diff.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: the rework does what round 1 asked, plus subtask 7 (Amendment 1), and nothing more; divergence 4 now has a test |
| 2 | Type check | pass apart from the owner's live-check gate (below) |
| 3 | Behaviour against the spec | pass: round-1 finding 1 is resolved; eval regressions accepted by the owner (below) |
| 4 | Tests prove the behaviour | findings (1): 25 mutants, 23 killed, 2 survived (C14, C14b: finding 2, Worth a look) |
| 5 | Conventions (`CLAUDE.md`) | pass: no new import; the rework touches only `chat.py` and tests |
| 6 | Numbers in prose | pass: 1135 pytest (1131 + 4 new), reproduced |
| 7 | Documentation | pass: `CLAUDE.md` and `REVIEW-POLICY.md` list `chat.py` as Amendment 1 says; README's "Chat in a browser" is still accurate |
| 8 | Guardrails and hygiene | pass: no dependency or secret; the refusal text goes through `_page`, which escapes it |
| 9 | Repository-specific footguns | pass (the list is empty) |

## Type check

```
type-check: FAIL (intent 37, feature)
  error: A live check is owed and not recorded. Do the steps in intents/37-chat-ui/review.md → ## Live check, then set live_checked: <date> in intents/37-chat-ui/metadata.yml.
  note:  15 file(s), 1284 line(s) changed outside intents/.
```

The only error is the owed live check, the owner's gate (the review skill's
one exception), not rework.

## Round-1 findings and their resolution

1. **HIGH, the refusal was never shown: resolved.**
   - **The fix.** `chat.py:195` keeps `take_turn`'s answer. At `:200-202`,
     on `REFUSAL_TEXT`, the handler re-renders the page with the refusal as
     the message line: status 200, no draft, nothing added to `history` or
     `transcript`.
   - **Tests.** `tests/test_chat.py:171-201` checks:
     - the refusal is on the POST response, for an input block and for an
       output block;
     - it appears exactly once;
     - the status is 200;
     - `q2` is in neither the response nor the next GET;
     - the refusal is gone on the next GET.
   - **The 200 needs no decision.** It meets B4/AC5 and the plan's
     "refusal on the page", and it is the fix round 1 prescribed. B6's 303 is
     for a request that runs a turn. Plan A5's codes are for errors.
2. **MEDIUM, H6: resolved.** The table rows for Origin
   `http://127.0.0.1:53001` and Host `127.0.0.1:53001` kill H6 and H6b.
3. **MEDIUM, M9: resolved.** The draft is asserted on the UNAVAILABLE path
   (`tests/test_chat.py:325`).
4. **MEDIUM, X6 and X7: resolved.**
   `test_a_failing_client_factory_exits_1_with_unavailable_and_serves_nothing`
   (`tests/test_chat_cli.py:92-106`) checks:
   - exit 1;
   - `UNAVAILABLE` on stderr;
   - a traceback only with `--debug`;
   - `serve` never called.
5. **MEDIUM, `chat.py` missing from the lists: resolved by Amendment 1**
   (owner: "a").
   - `REVIEW-POLICY.md` changes exactly two lines. The Reviewed row's
     "by meaning" list and live-check rule 1 each gain `src/advisor/chat.py`.
   - `CLAUDE.md` gets the same two additions, plus "I/O and wiring".
   - `AGENTS.md` has none of these lists.
6. **LOW, C12: resolved** (`tests/test_conversation.py:22-28`).
7. **LOW, the ignored `repeat_last` parameter: resolved** (removed).
8. **LOW, C14: unchanged.** Carried as finding 2.
9. **LOW, a derived cap is dropped (B8): unchanged by design.** Carried as
   finding 3.

## Findings

1. **LOW** `src/advisor/chat.py:200-202`: reloading the refusal page resends
   the refused question.
   - **Why.** The refusal is a 200 response to a POST, so a browser reload
     (after its "resubmit?" prompt) posts it again. The 422 and 503 pages
     already behave this way under plan A5.
   - **Cost.** A turn number and a trace; for an output block, a second
     model call.
   - **Today.** The guardrails allow everything, so it cannot happen yet.
   - **If B6 should also hold for refusals:** keep the refusal in the
     session, redirect 303, and show it once on the next GET.
   - Worth a look.
2. **LOW** `src/advisor/conversation.py:64,75`: mutants C14 and C14b survive.
   - **What they do.** `with self._guard:` becomes `if True:`, in
     `get_or_create` and in `reset`. No test drives the store from
     concurrent threads.
   - **What is tested.** The per-conversation lock is
     (`test_two_turns_of_one_conversation_never_overlap`).
   - Worth a look.
3. **LOW**, model behaviour only: a `max_price` the model derives from an
   earlier answer is dropped with the §33 note (B8, as accepted). The live
   check watches it. Worth a look.

## Mutations

The reviewer ran 25 mutants. They ran in two private `git archive ab06751`
copies under the scratchpad (`r37r2`, `r37r2b`), never in the worktree, with
a baseline of 1135 passed. For each mutant the harness:

- asserted the target pattern occurred exactly once and that the file changed;
- ran the full suite with `-x`;
- restored the file and asserted it was byte-equal to the original.

The rework's lines (`chat.py:195`, `:200-202`):

| Id | Mutation | Result |
| --- | --- | --- |
| R1 | `if answer == REFUSAL_TEXT:` → `if False:` | killed: `test_a_blocked_input_gives_the_refusal_and_stays_out_of_the_history` |
| R2 | refusal response → 422 | killed: `test_a_refusal_is_not_shown_as_a_turn_in_the_history_but_the_user_sees_it_once` |
| R3 | refusal page keeps `draft=text` | killed: same test |
| R4 | `error=REFUSAL_TEXT` → `""` | killed: `test_a_blocked_input_gives_the_refusal…` |
| R5 | refusal returns a 303 redirect (round-1 behaviour) | killed: `test_a_blocked_input_gives_the_refusal…` |
| R6 | the answer ignored | killed: `test_post_ask_redirects_303_and_reloading_does_not_resubmit` |
| R7 | `==` → `!=` | killed: same test |

Round-1 survivors:

| Id | Mutation | Result |
| --- | --- | --- |
| H6 | Origin membership → `startswith` | killed: `test_request_allowed_table[127.0.0.1:5300-http://127.0.0.1:53001-POST-False]` |
| H6b | Host membership → `startswith` | killed: `test_request_allowed_table[127.0.0.1:53001-None-GET-False]` |
| M9 | `draft=""` on UNAVAILABLE | killed: `test_an_unexpected_exception_shows_unavailable_without_a_traceback` |
| X6 | `except ZeroDivisionError:` | killed: `test_a_failing_client_factory_exits_1_with_unavailable_and_serves_nothing` |
| X7 | no `--debug` traceback | killed: same test |
| C12 | no eviction in `reset` | killed: `test_reset_on_a_new_id_keeps_at_most_20_and_drops_the_least_recently_used` |
| C14 | `get_or_create`'s guard → `if True:` | **survived** (finding 2) |
| C14b | `reset`'s guard → `if True:` | **survived** (finding 2) |

A sample of round 1's killed mutants near the changed lines was re-run, and
all were killed again:

| Id | Location | Mutation |
| --- | --- | --- |
| K1 | `:199` | 503 → 200 |
| K2 | `:197` | the draft dropped |
| K3 | `:193` | the 422 dropped |
| K4 | `:98` | the history check → `True` |
| K5 | `:101` | no `transcript.append` |
| K6 | `:190` | the empty question does not redirect |

## Not checked

- **Model behaviour in a real multi-turn conversation** (Ollama
  `qwen3:8b`): follow-ups, and the §33 note on a derived cap. This goes to
  the live check (rule 3).
- **A real browser and a real uvicorn bind:**
  - the 303 flow;
  - the cookie session;
  - Host and Origin as a browser sends them;
  - the reload-resubmit prompt (finding 1);
  - refusal from another machine.
- **A refusal shown live.** The guardrails allow everything, so it is proven
  only with patched guardrails.
- **`make_tracer` per turn in a long-running server** (memory and threads).
- **Concurrency of `ConversationStore`** (C14 and C14b survive).
- **Round 1's other killed mutants were not re-run.** Their code is unchanged
  since `2466684`: the rework touches only `chat.py:195-202` in `src`.
- **No mutants** in `tests/`, `scripts/intent-check-lib.mjs` or the docs.

## Live check

- **Owed:**
  - **Rule 1:** `src/advisor/chat.py`, listed since Amendment 1.
  - **Rule 3:** the Not-checked items above.
- **Steps**, in `C:/Users/eric/src/product-advice-agent-wt/37-chat-ui`:
  1. **Start.** With `ollama serve` running and `qwen3:8b` pulled, run
     `uv run advisor-chat` and open `http://127.0.0.1:5300`.
     - You should see: the terminal prints
       `serving http://127.0.0.1:5300; Ctrl+C stops it`. The page shows the
       title "Product advisor", no turns, a text box, "Send" and "New
       conversation".
  2. **Follow-ups.** Ask "Do you have headphones under 150 euros?", then
     "anything cheaper than the second one?", then "which of those has the
     longest battery?".
     - You should see: each answer follows from the earlier turns and names
       real catalogue products. No answer claims a price limit you never
       gave.
  3. **No invented cap.** Ask "cheap laptop", then "something cheaper".
     - You should see: no invented price limit (for example "under 500
       euros").
  4. **Escaping.** Type `<b>x</b>` and send.
     - You should see: it shows literally as `<b>x</b>`, not bold.
  5. **Window note.** Send at least 8 questions in one conversation.
     - You should see: "The advisor no longer sees your first 2 messages."
       All 8 turns stay visible.
  6. **New conversation.** Click "New conversation", then ask "and
     cheaper?".
     - You should see: an empty page after the click. "and cheaper?" gets a
       clarifying answer, not a continuation.
  7. **Tracing.** With the three `LANGFUSE_*` variables set and the local
     stack up, restart `advisor-chat` and take three turns. Then send about
     ten more while watching the Python process in Task Manager.
     - You should see: each turn is its own trace, tagged `chat`, `turn:1`,
       `turn:2`, `turn:3` and one shared `conversation:<hex>`. The trace input
       is the current question only. Memory and thread count do not keep
       climbing.
  8. **Model down.** Stop Ollama and send a question.
     - You should see: the "cannot reach Ollama" message, with your question
       still in the box. Start Ollama and send again: it answers with no
       restart.
  9. **Not reachable from elsewhere.** From another machine, open
     `http://<this machine's LAN IP>:5300`.
     - You should see: no connection.
  10. **CLI unchanged.** Ctrl+C the server, then run
      `uv run advisor "headphones under 150 euros"`.
      - You should see: the server exits cleanly, and the CLI prints one
        answer as before (B15).
  - **The refusal path cannot be shown live:** the guardrails allow
    everything.

## Eval run

- **Full run:** `evals/runs/20261207T155915Z-ollama.json` (ollama,
  qwen3:8b), made by the coordinator in the worktree at `ab06751`.
  `advisor-analysis hashes` exits 0 (cases, prompt and catalogue match).
- **`compare` against `evals/baseline.json`** (the §33 run, 44/50): 38/50.
  - Fixed (1): `norvik-fold-cheap-student`.
  - Regressed (7):
    - `out-of-stock-quiet-pro`;
    - `monitor-small-desk-400`, ERROR;
    - `smartwatch-gps-apps-minimalist`, ERROR;
    - `smartwatch-eink-barometer-200`, ERROR;
    - `norvik-canvas-school` (accepted in round 1);
    - `heartrate-training-zones`;
    - `camera-wet-weather-300`.
  - The three ERRORs are Ollama `ReadTimeout`s, made while mutation suites
    ran on the same machine.
- **Re-runs:** the six cases other than `norvik-canvas-school`, three times
  each with `--only` (`20261207T163612Z`, `…163902Z`, `…164219Z`):
  - `monitor-small-desk-400`, `smartwatch-gps-apps-minimalist` and
    `smartwatch-eink-barometer-200`: PASS in 3 of 3. Noise.
  - `out-of-stock-quiet-pro`: failed 1 of 3. It failed in 28 of 36 earlier
    runs in `evals/runs/`.
  - `heartrate-training-zones`: failed 2 of 3. It failed in 23 of 27
    earlier runs.
  - `camera-wet-weather-300`: failed 1 of 3. It passed in 24 of 27 earlier
    runs.
- **Reading.** With no history (every eval case), `run_agent` builds the same
  messages as `main` and `customer_text((), q) == q`. Single-turn behaviour is
  therefore the same as `main`'s, and `agent.py` is unchanged since round 1,
  where these three cases passed. The flips are model variation.
- **Accepted by the owner:** "accept regressions", covering
  `out-of-stock-quiet-pro`, `heartrate-training-zones` and
  `camera-wet-weather-300`. `norvik-canvas-school` was accepted in round 1.

## Verified myself vs. taken on trust

- **Coordinator, re-run**, in the worktree at `ab06751`:
  - `npm run verify`: exit 0, 1135 passed.
  - `npm run check:intent`: FAIL, with only the live-check error (above).
- **Coordinator, re-run:** the mutants H6, M9, X6, X7, C12, C14 and C14b,
  each applied in the worktree with a copy backup and the full suite run with
  `-x`.
  - H6, M9, X6, X7 and C12 were killed by the same tests the reviewer names.
  - C14 and C14b survived.
  - Each was restored by copy, and `git status --short` was clean afterwards.
- **Coordinator, re-run:** read `run_agent`'s history handling and
  `customer_text` (`src/advisor/conversation.py:28-34`), which confirms the
  single-turn reading above.
- **Coordinator, re-run:** the eval run, `hashes` (exit 0), `compare`, and
  the three `--only` re-runs. The report was copied to the main checkout's
  `evals/runs/`.
- **Reviewer:**
  - orientation;
  - `owes-run` (owed: `agent.py`);
  - `sdlc:scan --sample-due auto --exclude 37` (sampled: no);
  - the unchanged paths (`cli.py`, `tracer.py`, `tracing.py`, `guardrails.py`,
    `models/`, `prompts/`, `evals/`, `infra/`);
  - the full rework diff;
  - the 25 mutants.
- **Taken on trust:**
  - round 1's killed mutants that were not re-run;
  - FastHTML escaping of the error line (proven for turns; the refusal is a
    fixed constant);
  - §33's semantics as merged on `main`.

# Round 1 (history)

# §37 review — A very simple chat UI with multi-turn conversation

verdict: rework
tier: reviewed
reviewed-commit: 2466684
main: 71cc0c7
round: 1
sampled: no
run: auto
live-check: owed

Tier: Reviewed. `metadata.yml` sets `review_tier: reviewed`, and the HIGH
finding below would raise it to Reviewed anyway. By path alone,
`agent.py`, `conversation.py` and `chat.py` are Attested and
`scripts/intent-check-lib.mjs` is Reviewed. Five findings need rework and one
needs a decision (finding 5), so the auto run stops for the owner.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | findings (1): divergence 4 (`main` catches a failing `client_factory`) is unplanned and untested (finding 4); divergences 1, 2, 3 and 5 are acceptable |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | findings (1): B4/AC5, the refusal is never shown on the page (finding 1); eval run: one regression, accepted by the owner (below) |
| 4 | Tests prove the behaviour | findings (5): 82 mutants, 75 killed, 7 survived (one equivalent) |
| 5 | Conventions (`CLAUDE.md`) | pass: the web-framework importers are exactly `evals/view.py` and `chat.py`; `langfuse` only through `advisor.tracing`; binds 127.0.0.1 only; no socket or model in the tests |
| 6 | Numbers in prose | pass: 6 turns, 20 conversations, port 5300 and 1000 characters are each pinned by a constant and a killing test; 1131 pytest reproduced |
| 7 | Documentation | findings (1): README and CLAUDE.md are updated (the "view.py is the only module" sentence now names `chat.py` too), but the live-check and Reviewed-by-meaning lists do not name the new entry point `chat.py` (finding 5) |
| 8 | Guardrails and hygiene | pass: no new dependency (a console script only); no secret (test key `placeholder-key`); user and model text HTML-escaped (probed with `</textarea>` and an error text); session cookie httponly, samesite=lax, per-process random key; nothing written to disk |
| 9 | Repository-specific footguns | pass (the list is empty) |

## Type check

```
type-check: PASS (intent 37, feature)
  note:  14 file(s), 1239 line(s) changed outside intents/.
```

## Findings

1. **HIGH** `src/advisor/chat.py:98,200`: a guardrail-blocked turn is never
   shown to the customer. `take_turn` returns `REFUSAL_TEXT` and keeps it out of
   `history` and `transcript`. `ask` discards that return value and answers
   `303 → /`, and `_page` renders only the transcript. The question silently
   disappears and the refusal is never displayed. Spec B4/AC5 say a blocked
   turn "returns `REFUSAL_TEXT`", and the plan's test row for B4/AC5 says
   "refusal on the page". The test
   `tests/test_chat.py:192` (`test_a_refusal_is_not_shown_as_a_turn_in_the_history_but_the_user_sees_it_once`)
   only asserts `"q2" not in page`. The reviewer reproduced it in a scratch
   copy: `REFUSAL_TEXT` was in neither the POST body nor the next GET. The
   coordinator confirmed it by reading: `REFUSAL_TEXT` appears in `chat.py`
   only at the `!=` on line 98. Today the guardrails allow everything, so a
   live run cannot show the bug, but the seam is broken for the first real
   guardrail. Needs rework: when `take_turn` returns `REFUSAL_TEXT`, show it on
   the page without adding it to `history` or `transcript`. For example,
   re-render the page with it as the message line, as the 422 and 503 paths
   already do. Make the AC5 tests assert that `REFUSAL_TEXT` is on the page,
   for both input and output blocks.
2. **MEDIUM** `src/advisor/chat.py:75`: mutant H6 survives. Replacing the
   exact Origin set membership with `any(origin.startswith(f"http://{h}") for
   h in own)` passes the suite, so `http://127.0.0.1:53001` (another local app)
   could POST. The plan names `startswith` matching as a mutation the table
   kills, but no row covers it. Needs rework: add `test_request_allowed_table`
   rows for origin `http://127.0.0.1:53001` (POST, refused) and host
   `127.0.0.1:53001` (refused).
3. **MEDIUM** `src/advisor/chat.py:199`: mutant M9 survives. With `draft=""`
   on the generic-exception (UNAVAILABLE) path the suite stays green. B9 says
   the failed question "stays in the text box" for any failure, but only the
   `ModelUnreachableError` path asserts the draft. Needs rework: assert the
   draft (`">q</textarea>"`) in
   `test_an_unexpected_exception_shows_unavailable_without_a_traceback`.
4. **MEDIUM** `src/advisor/chat.py:279-282`: mutants X6 (`except Exception`
   narrowed to `except ZeroDivisionError`) and X7 (`--debug`'s
   `traceback.print_exc()` removed) survive. This is the implementer's
   unplanned divergence 4, with no test. Needs rework: add a
   `tests/test_chat_cli.py` test where `client_factory` raises. It asserts
   exit 1, `UNAVAILABLE` on stderr and `serve` never called, and with
   `--debug`, a traceback on stderr.
5. **MEDIUM** `REVIEW-POLICY.md` ("Live checks" rule 1, the Reviewed-by-meaning
   row) and `CLAUDE.md` ("Live checks", "Reviewed tier by meaning"):
   `src/advisor/chat.py` is a second entry point that sends model text to a
   user with no human in between, and neither list names it. A later change to
   `chat.py` alone would be Attested and owe no live check, while the same
   change in `cli.py` would be Reviewed with a live check. Needs decision:
   whether to add `src/advisor/chat.py` to live-check rule 1 and to the
   Reviewed-by-meaning paths. That edits `REVIEW-POLICY.md`, which is itself
   Reviewed tier and the owner's call, and would be scope beyond the plan.
6. **LOW** `src/advisor/conversation.py:79-80`: mutant C12 survives. Removing
   the eviction loop in `reset` passes the suite. A session whose first
   request is `POST /new` grows the store to 21 until the next
   `get_or_create`. B10's "at most 20" is not proven for `reset`. Needs rework:
   a `tests/test_conversation.py` test that `reset` on a new id with 20 stored
   leaves 20 and drops the least recently used.
7. **LOW** `tests/test_chat.py:68`: `build(..., repeat_last=...)` is accepted
   and ignored, because the `Answerer` double always repeats its last reply.
   The tests at `:172`, `:183` and `:298` pass it as if it mattered. Needs
   rework: drop the parameter and those arguments, or have `Answerer` honour
   it.
8. **LOW** `src/advisor/conversation.py:64,75`: mutant C14 survives. Removing
   `ConversationStore._guard` passes the suite, because no test exercises
   concurrent `get_or_create` or `reset`. A deterministic test is hard to
   write, and the per-conversation lock (T1) is tested. Worth a look.
9. **LOW** spec B8 interaction, model behaviour only: in a follow-up such as
   "anything cheaper than the second one?", a `max_price` the model derives
   from a price in an earlier answer is dropped, with `ignored_filters` and the
   note, because answers never count (B8, as accepted). This is not a defect.
   The live check watches whether those answers stay sensible. Worth a look.

## Mutations

The reviewer ran 82 mutants in private `git archive 2466684` copies under the
scratchpad (`r37`, `r37b`, `r37c`), never in the worktree. Each mutant
changed its file, was restored from the original bytes, and ran the full suite
with `-x`. The baseline there was 1131 passed.

Survived:

| Id | Target | Mutation | Result |
| --- | --- | --- | --- |
| H6 | `chat.py:75` | exact Origin membership → `startswith` | survived (finding 2) |
| M9 | `chat.py:199` | `draft=text` → `draft=""` (UNAVAILABLE path) | survived (finding 3) |
| X6 | `chat.py:279` | `except Exception:` → `except ZeroDivisionError:` | survived (finding 4) |
| X7 | `chat.py:280-281` | remove `if debug: traceback.print_exc()` | survived (finding 4) |
| C12 | `conversation.py:79-80` | remove the eviction loop in `reset` | survived (finding 6) |
| C14 | `conversation.py:64` | `with self._guard:` → `if True:` | survived (finding 8) |
| C15 | `Conversation.lock` | `threading.Lock` → `threading.RLock` | survived, equivalent: not a finding |

Killed, with the first failing test:

- `conversation.py`:
  - C1 `[-6:]`→`[:6]` → `test_a_limit_from_a_turn_that_left_the_window_is_dropped_through_the_page`
  - C2 `MAX_HISTORY_TURNS` 7 → `test_a_note_says…`
  - C3 `MAX_CONVERSATIONS` 21 → `test_the_21st_conversation…`
  - C4 answers in `customer_text` → `test_a_number_only_in_an_earlier_answer_is_dropped`
  - C5 → `test_customer_text_is_the_questions_oldest_first…`
  - C6 → `test_a_price_limit_stated_in_an_earlier_customer_turn_is_kept`
  - C7, C11 → `test_new_conversation_clears…`
  - C8 → `test_a_note_says…`
  - C9 → `test_a_recently_used_conversation_survives`
  - C10, C13 → `test_the_21st_conversation…`
- `agent.py`:
  - A1, A2, A3, A7 → `test_history_is_replayed_as_user_assistant_pairs…`
  - A4, A5 → `test_a_price_limit_stated_in_an_earlier_customer_turn_is_kept`
  - A6 → `test_answer_question_returns_str_and_does_not_touch_the_history`
- `chat.py`:
  - `request_allowed`: H1 to H5, each by a `test_request_allowed_table` row, or by `test_two_turns_show_in_order…` (H5).
  - `take_turn`: T1 to T9, killed by:
    - `test_two_turns_of_one_conversation_never_overlap`
    - `test_a_failed_turn_still_takes_a_number`
    - `test_each_turn_makes_one_tracer_with_the_tags`
    - `test_new_conversation_clears…`
    - `test_a_blocked_input_gives_the_refusal…`
    - `test_two_turns_show_in_order…`
  - `_page`: P1 to P6, killed by:
    - `test_a_note_says…`
    - `test_a_question_over_1000_characters…`
    - `test_html_in_a_question_or_an_answer_is_escaped`
    - `test_two_turns_show_in_order…`
  - `make_app`: M1 to M8 and M10 to M15, killed by:
    - `test_the_session_secret_is_generated_per_app`
    - `test_a_foreign_host_gets_403_on_every_route`
    - `test_two_sessions_do_not_see_each_other`
    - `test_empty_question_changes_nothing`
    - `test_a_question_over_1000_characters…`
    - `test_a_model_failure_shows_its_message_and_keeps_the_question`
    - `test_an_unexpected_exception_shows_unavailable_without_a_traceback`
    - `test_post_ask_redirects_303_and_reloading_does_not_resubmit`
    - `test_new_conversation_clears…`
    - `test_two_turns_show_in_order…`
  - `serve`: S1 and S2 → `test_serve_binds_to_loopback_only`.
  - `_parse_args`: R1 to R6, killed by:
    - `test_a_bad_port_or_argument_exits_2[…]`
    - `test_library_log_lines_stay_off_stderr_without_debug`
    - `test_it_serves_on_loopback_and_prints_the_address`
  - `main`: X1 to X5 and X8 to X16, killed by:
    - `test_unknown_provider_bad_ollama_url_and_catalogue_error_exit_1`
    - `test_anthropic_without_a_key_exits_1_with_the_cli_message`
    - `test_the_tracer_factory_uses_make_tracer_with_the_tags`
    - `test_it_serves…`
    - `test_library_log_lines_stay_off_stderr_without_debug`
    - `test_a_bad_port_or_argument_exits_2[args0]`

The HIGH finding also needs a new test. A mutant that removes the refusal
display cannot be enumerated yet, because the code does not exist.

## Not checked

- **Model behaviour in a real conversation** (Ollama `qwen3:8b`). This covers:
  - whether follow-ups are answered from the earlier turns;
  - how the model reacts to §33's `ignored_filters` note on a cap it derived
    from an earlier answer.

  This bears on what a user receives, so it is the live check (rule 3).
- **A real browser and a real uvicorn bind.** This covers:
  - the 303 flow;
  - the cookie session across reloads;
  - Host and Origin as a browser sends them;
  - refusal from another machine.

  `TestClient` stands in for all of these.
- **`make_tracer` building a new Langfuse client per turn** in a long-running
  server (memory and threads). Only a live run with `LANGFUSE_*` set shows it.
- **Concurrency of `ConversationStore`** (C14 survives). There is no stress
  test.
- **Mutation scope:** no mutants in `tests/`, `scripts/intent-check-lib.mjs`
  (its `CORE_CODE` entry is covered by `npm run test:kit`) or the docs.

## Live check

- **Owed:** rule 3. It covers the Not-checked items: model behaviour in a
  multi-turn conversation, a real browser and uvicorn bind, and per-turn
  Langfuse clients. Rule 1 is not triggered: `git diff main...HEAD` is empty
  for `cli.py`, `tracer.py`, `tracing.py`, `guardrails.py`, `models/`,
  `prompts/`, `evals/` and `infra/`.
- **Steps** (after the rework lands, in
  `C:/Users/eric/src/product-advice-agent-wt/37-chat-ui`):
  1. **Start.** With `ollama serve` running and `qwen3:8b` pulled, run
     `uv run advisor-chat` and open `http://127.0.0.1:5300`.
     - You should see: the terminal prints
       `serving http://127.0.0.1:5300; Ctrl+C stops it`. The page shows the
       title, an empty conversation, a text box, "Send" and "New conversation".
  2. **Follow-ups.** Ask "Do you have headphones under 150 euros?", then
     "anything cheaper than the second one?", then "which of those has the
     longest battery?".
     - You should see: each answer follows from the earlier turns and names
       real products. The second answer stays consistent with the first
       answer's prices and claims no price limit you never set.
  3. **No invented cap.** Ask "cheap laptop", then "something cheaper".
     - You should see: no invented price limit (for example "under 500
       euros").
  4. **Escaping.** Type `<b>x</b>` and send.
     - You should see: it shows literally as `<b>x</b>`, not bold.
  5. **Window note.** Send at least 8 questions in one conversation.
     - You should see: a note reading "The advisor no longer sees your first 2
       messages." All 8 turns stay visible.
  6. **New conversation.** Click "New conversation".
     - You should see: an empty page. "and cheaper?" now gets a clarifying
       answer, not a continuation.
  7. **Tracing.** With the three `LANGFUSE_*` variables set (local stack up),
     restart `advisor-chat` and take three turns. Then send about ten more
     while watching the process in Task Manager.
     - You should see: each turn is its own trace, tagged `chat`, `turn:1`,
       `turn:2`, `turn:3` and one shared `conversation:<hex>`. The trace input
       is the current question only. Memory and thread count do not keep
       climbing.
  8. **Model down.** Stop Ollama and send a question.
     - You should see: the "cannot reach Ollama" message, with your question
       still in the box. Start Ollama and send again: it answers with no
       restart.
  9. **Not reachable from elsewhere.** From another machine, open
     `http://<this machine's LAN IP>:5300`.
     - You should see: no connection.
  10. **CLI unchanged.** Ctrl+C the server, then run
      `uv run advisor "headphones under 150 euros"`.
      - You should see: the server exits 0, and the CLI prints one answer as
        before (B15).

## Eval run

- **Full run:** `evals/runs/20261207T150442Z-ollama.json` (ollama,
  qwen3:8b), made by the coordinator in the worktree at `2466684`.
  `advisor-analysis hashes` exits 0 (cases, prompt and catalogue match).
- **`compare` against `evals/baseline.json`** (the §33 run,
  `20261125T144610Z-ollama.json`, 44/50): 42/50. Fixed 0, added 0, removed 0.
  Regressed (2):
  - `out-of-stock-quiet-pro`, PASS → FAIL.
  - `norvik-canvas-school`, PASS → FAIL. The failure: "price of P-349 (Lumino
    Glide 2), P-293 (Ostrel Page 12) not stated".
- **Re-runs:** both cases, three times each with `--only` (reports
  `20261207T153641Z`, `…153706Z`, `…153743Z`).
  - `out-of-stock-quiet-pro`: PASS in 3 of 3. Run noise, not a regression.
  - `norvik-canvas-school`: FAIL, PASS, FAIL. It counts as a regression. In
    the earlier qwen3:8b reports in the main checkout's `evals/runs/` it
    failed in 27 of 29 runs and errored in the other 2; the §33 baseline's
    PASS was the outlier. A single-turn eval passes no history.
  - **Accepted by the owner:** "accept the norvik-canvas-school regression".

## Verified myself vs. taken on trust

- Coordinator, re-run, in the worktree at `2466684`:
  - `npm run verify`: exit 0, 1131 passed.
  - `npm run check:intent`: PASS (above).
  - `npm run sdlc:scan -- --sample-due auto --exclude 37`: sampled: no.
- Coordinator, re-run: the six surviving mutants (H6, M9, X6, X7, C12, C14).
  Each was applied in the worktree with a copy backup and the full suite was
  run with `-x`. All six survived, as the reviewer reported. Each was
  restored by copy, and `git status --short` was clean afterwards.
- Coordinator, re-run: read `take_turn` (`chat.py:79-102`), the `/ask`
  handler (`chat.py:186-200`) and the three refusal tests
  (`tests/test_chat.py:172-196`). This confirms finding 1.
- Coordinator, re-run, the eval run:
  - `uv run advisor-eval`, then `advisor-analysis hashes` (exit 0) and
    `compare`, then the three `--only` re-runs.
  - The full report was copied to the main checkout's `evals/runs/`.
- Reviewer:
  - Orientation: the branch at `2466684`, local `main` at `71cc0c7` (contained
    in the branch); the branch is not on `origin`.
  - The paths that must not change are unchanged.
  - The probes in a scratch copy: refusal, escaping and the cookie flags.
  - The 82 mutants.
- Taken on trust:
  - That FastHTML 0.14.14 injects `session` only into an unannotated
    parameter (divergence 1). It is tested through `request.session`.
  - §33's `unstated_price_filters` semantics as merged on `main`.
  - The reviewer's 76 killed mutants, which were not re-run.
