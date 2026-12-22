# product-advice-agent

A small product-advice agent for a synthetic electronics catalogue, with evaluation, tracing and guardrails.

Run with the AI-native SDLC from the start. See [`sdlc.md`](sdlc.md) for how
a change moves from intent to merge, [`OVERVIEW.md`](OVERVIEW.md) for the
snapshot, and `npm run queue` for what is queued. The stack decision is in
[`docs/decisions/0001-stack.md`](docs/decisions/0001-stack.md).

## Install

Needs [uv](https://docs.astral.sh/uv/) (Python >= 3.12 is fetched if absent)
and Node >= 22 for the kit's scripts.

```
uv sync            # or: npm run setup:worktree  (uv sync --frozen)
```

## Configure

```
cp .env.example .env     # then edit; .env is gitignored
```

With nothing set, the advisor answers through a local model in
[Ollama](https://ollama.com), with no key and no API cost:

1. Install Ollama and make sure it is running (the Ollama app, or
   `ollama serve`).
2. `ollama pull qwen3:8b` (about 5 GB).
3. `uv run advisor "..."` (see Run).

The question stays on your machine apart from traces to your own Langfuse.
`ADVISOR_OLLAMA_URL` (default `http://localhost:11434`, must be `http://` or
`https://`) says where Ollama is; if you point it at another machine, your
questions go there. `OLLAMA_HOST` is not read.

To use Claude instead, set `ADVISOR_MODEL_PROVIDER=anthropic` and
`ANTHROPIC_API_KEY` (model default `claude-haiku-5-5`, override with
`ADVISOR_MODEL`). **A `.env` copied from the old `.env.example` pins
`ADVISOR_MODEL_PROVIDER=anthropic` and so keeps using Claude: remove that
line to get the local default.**

Tracing is on only when `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY` and
`LANGFUSE_SECRET_KEY` are all set. Every trace is tagged `provider:<name>`
and `model:<name>`. Traces from `advisor-eval` also carry `eval`, `run:<stamp>`
and `case:<id>` (see "Evaluating answers").

If the run cannot reach Ollama it prints `Ollama is not reachable at <url>.
Start Ollama (the Ollama app, or "ollama serve") and try again.` If the model
is not pulled it prints `Model '<model>' is not available in Ollama. Run:
ollama pull <model>`. Both exit 1.

### Comparing providers

Run these 5 questions once with the default (Ollama) and once with
`ADVISOR_MODEL_PROVIDER=anthropic`, with Langfuse tracing on:

1. I need noise-cancelling headphones under 200 euros.
2. Which phone with at least 128 GB of storage is the cheapest one in stock?
3. Compare the laptops you have for someone who edits video.
4. Do you have a smartwatch with GPS under 150 euros?
5. I want a gift for a gamer, budget 80 euros.

In the Langfuse UI, filter traces by tag `provider:ollama` and then
`provider:anthropic` and read the answers, model names, token usage and
latency side by side. Nothing is committed.

## Run

```
uv run advisor "I need noise-cancelling headphones under 200 euros"
```

Prints the answer and exits 0. If the model answers without searching the
catalogue, the agent asks it once to search first. A blank question exits 2 with a usage line;
another model or network failure prints "The advisor is unavailable right now."
and exits 1 (`--debug` shows the traceback).

## Chat in a browser

```
uv run advisor-chat            # then open http://127.0.0.1:5300
uv run advisor-chat --port 5400
```

A one-page chat where you ask follow-up questions. The advisor sees your last 6
exchanges (questions and the answers shown, not earlier search results); older
ones are dropped from what it sees and the page says so. "New conversation" starts
again. It is local only: bound to 127.0.0.1, no login, nothing saved to disk, up to
20 conversations kept in memory and forgotten on restart. A request with another
`Host`, or a POST from another site, gets 403. With the Langfuse variables set,
each turn is its own trace tagged `chat`, `conversation:<id>` and `turn:<n>`. The
default provider is still local Ollama (`ADVISOR_MODEL_PROVIDER` as above).

## Trace to a local Langfuse (optional)

```
cp infra/langfuse/.env.example infra/langfuse/.env   # set every secret (see the file)
docker compose -f infra/langfuse/docker-compose.yml up -d
```

Open http://localhost:3000, create an account, an organisation and a
project, create API keys, and put `LANGFUSE_HOST=http://localhost:3000`
and the two keys in the root `.env`. Each run then appears as one trace
(input check, model calls with token usage, tool calls, output check). A
tool call shows the products the tool returned (up to 10 rows, the same
rows the model received) next to `result_count`.
All ports are bound to 127.0.0.1. The stack is Langfuse v4 with every image
pinned to an exact version. `docker compose ... down -v` removes the stored
traces. The compose file needs `infra/langfuse/.env` to exist; to only
check that it parses, run `docker compose --env-file infra/langfuse/.env.example
-f infra/langfuse/docker-compose.yml config -q`.

**Memory.** ClickHouse is capped by the container's 1500m limit, and sizes
its own server memory at 90% of that (about 1.3 GB, its default ratio). The
config `infra/langfuse/clickhouse/low-memory.xml` also turns off
its own diagnostic log tables (`query_log` stays). On an existing install, free
the old tables once with `docker compose -f infra/langfuse/docker-compose.yml
exec clickhouse sh -c 'clickhouse-client --user clickhouse --password
"$CLICKHOUSE_PASSWORD" -q "TRUNCATE TABLE system.trace_log"'` (repeat for
`text_log`, `metric_log`, `asynchronous_metric_log`, `part_log`,
`processors_profile_log`); not automated.
`langfuse-web` and `langfuse-worker` are each capped at 1 GB, with a 512 MB Node heap
(`NODE_OPTIONS`), so they collect garbage before the container limit.

**Coming from the v3 stack.** v4 replaces v3; it is not upgraded in place.
Run `docker compose -f infra/langfuse/docker-compose.yml down -v` first (this
deletes the v3 traces), then `up -d`, and create the account, project and
keys again. The traces are local test data, and the in-place path needs the
latest v3, finished background migrations and a backup, with no way back. If
you have data to keep, follow
https://langfuse.com/self-hosting/upgrade/upgrade-guides/upgrade-v3-to-v4.

**Updating a pin.** Change the tag in `infra/langfuse/docker-compose.yml`,
then run `npm run verify` (`tests/test_compose.py` checks the pins).
`npm run check:pins` (needs Docker and network; not part of verify) shows
whether each pin still resolves, and the newer MinIO digest.

## Evaluating answers

```
uv run advisor-eval                       # all cases in evals/cases.jsonl
uv run advisor-eval --only nc-headphones-under-200,gps-watch
uv run advisor-eval --cases other.jsonl --report-dir some/dir --debug
uv run advisor-eval --provider ollama     # local model (qwen3:8b unless --model)
uv run advisor-eval --provider anthropic  # claude-haiku-5-5 unless --model; needs ANTHROPIC_API_KEY
uv run advisor-eval --repeat 3            # the selected cases three times, three reports (1..10)
```

`--provider` and `--model` win over `ADVISOR_MODEL_PROVIDER` and
`ADVISOR_MODEL`; `--provider` without `--model` uses that provider's default
model. An Anthropic run **costs money** and needs `ANTHROPIC_API_KEY`.

The suite asks each question in `evals/cases.jsonl` once, through the same
agent as `advisor`, and scores the answer with fixed checks. There is no
judge model. **A run uses a real model**: the local one by default (slow on
CPU, minutes for the 50 cases), or Anthropic when `ADVISOR_MODEL_PROVIDER` is
set (cents per run). It reads the same environment and `.env` as `advisor`.
When `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are all
set, each case is also one Langfuse trace (the same spans as an `advisor`
run), tagged `eval`, `provider:<name>`, `model:<name>`, `run:<stamp>` and
`case:<id>`, and, for a case with dimensions, `feature:<v>`,
`scenario:<v>` and `persona:<v>`. The stamp is the run's start, as in the report's filename
`evals/runs/<stamp>-<provider>.json`. In the Langfuse UI, filter on tag `eval`,
then on `run:<stamp>` from the report's filename. Tracing never changes the
scores, output or report (apart from `duration_s`); with Langfuse down, a run
takes up to 5 s longer per case.

Each case prints `PASS`, `FAIL` (with the failing reasons) or `ERROR` (the
model call failed), then a total. A report with the answers, search calls and
checks goes to `evals/runs/<UTC time>-<provider>.json` (gitignored). Exit
code 0 when every case passes, 1 when any fails or errors, 2 for a bad case
file or bad arguments.

Checks (a product is cited by its id, `P-` and three digits, as the prompt
asks):

- **grounded**: every cited id is in the catalogue.
- **names**: a cited id is not written under another product's name. Each
  occurrence of a known id looks at up to 80 characters either side, on its
  line, up to the neighbouring ids (a name right before the next id is that
  id's own); it fails when that window names another
  catalogue product and not the cited one. No name nearby passes (longest
  name wins, case and hyphens ignored). Its reason reads "P-009 is the
  Pelagic Go 13, cited as Auralis Home 1".
- **invented**: a cited id is not written under a name the catalogue lacks.
  It reads the name slot: up to five capitalised words (a number counts)
  right before a known id on the same line, after any lead-in word, list
  number, leading "The"/"A"/"An" or sentence break, never past another id.
  It passes with fewer than two words, a catalogue name (that is `names`'
  business), the cited product's own name, a whole-word tail of it ("Go
  13"), a run ending in it (a capitalised lead-in such as "Recommend Auralis Home 1"), or a near spelling of it with the same numbers (similarity 0.85).
  A word that does not end in a letter or digit ("GPS.", "Price:", a name
  ending in `)`, `+`, `%` or `-`) ends the slot. Anything else fails, including a catalogue brand with a made-up model.
  Names after the id, in table cells or with no id are not read, and a
  one-word name is missed. A word put before the real name ("Norvik Auralis Home 1 (P-032)") passes, because the run then ends in the id's own name. Its reason reads "P-012 is the Tolvane Chrome 11,
  cited as Aurelis Home 2".
- **prices**: each cited product's price appears as a number (not which
  product it sits next to; the reason names each product); a cited
  out-of-stock product needs none when the answer says "out of stock".
- **expected** / **forbidden**: the case's `expect_ids` are cited, its
  `forbid_ids` are not.
- **declines** (off-topic cases): no product id is cited, or the answer is
  the refusal text. Wording is not judged.
- **stock**: a cited out-of-stock product comes with "out of stock".
- **search** (when the case has `expect_search`): at least one
  `search_products` call matched `category`, `max_price`, `min_price`,
  `in_stock_only` and `keywords_any`.
- **a-match** / **only-matches** (a case with `expect_properties`, which
  needs `expect_search`): `cites_a_match` wants at least one cited product
  that fits the case's `expect_search` (the same rule as the catalogue
  consistency check); `cites_only_matches` wants every cited product to fit.
  Cited ids that are not in the catalogue are left to **grounded**.

The suite reports; it does not gate anything, and `npm run verify` never runs
it (it tests the scorers and the runner with a scripted fake).

**Repeats (§39).** A model's answers vary between runs, so `--repeat N` (1 to 10,
default 1) runs the selected cases N times in a row with the same client and
settings. Each repeat is an ordinary report, readable by `compare`, `baseline`,
`view`, `judge` and `hashes`. With N = 1 nothing changes. With N > 1 repeat k is
written to `evals/runs/<group>-<provider>-r<k>.json` (`<group>` is repeat 1's
stamp) and gains `"repeat": {"group", "index", "of"}`; each repeat has its own
`started` and `run:<stamp>` tag, and its traces also carry `repeat:<k>`. Each
repeat prints its own lines, then `<p>/<t> passed over <N> repeats`. Exit 0 when
every case passed in every repeat, else 1; an unreachable or missing model on
the first case of any repeat stops the remaining repeats with exit 1 (the
reports already written stay). `--repeat` outside 1..10 exits 2 before any call.
A local run takes N times as long.

### Paired statistics for two sides (§39)

```
uv run advisor-analysis paired --a evals/runs/A.json --b evals/runs/B1.json evals/runs/B2.json evals/runs/B3.json
uv run advisor-analysis paired --a baseline --b <reports> [--out paired.md]
```

Compares side A with side B, each one report or several repeats of one
configuration. It calls no model, writes nothing unless `--out` is given (then
the same text), prints and exits 0, or exits 2 on bad input. It decides
nothing: each section ends with a sentence, never a verdict on the change.
`--a baseline` is the report `evals/baseline.json`'s `source` names, read from
`evals/runs/`.

- The case, not the repeat, is the unit. A case's rate on a side is its
  successes over the repeats that have a value; it favours the side with the
  higher rate. With one report a side this is exactly the discordant-pair split
  of McNemar's test.
- The test is the exact two-sided sign test on the cases that favour a side
  (integers; `p` to three decimals; level 0.05): "B better than A", "A better
  than B" or "no evidence of a difference" (never "no difference"). With fewer
  than 6 differing cases it says "too few to test" (and prints the counts and p);
  with none, "no case differs".
- Sections, in order: **1. Code checks** (passed/total per repeat, mean rate, the
  cases that favour each side with both rates such as `gps-watch: a 3/3, b 1/3`,
  `ERROR` counted as a failure); **2. Noise** (per side, the cases that passed in
  some repeats and failed in others; with one report: "one run: per-case noise is
  not measured"); **3. judge-no-fit verdicts** (§16, from
  `evals/judgements/<report stem>.jsonl`, a case needing a verdict on both sides;
  a report with no file is named); **4. Pairwise preferences** (from
  `evals/pairwise/`, below). Sections 3 and 4 each carry a trust label in their
  header: "judge trusted" only when the judge's `validation.md`
  (`evals/judge/validation.md`, `evals/pairwise/validation.md`) says
  "**Verdict: trusted.**" and its prompt sha256 is the one the judgements used;
  otherwise "advisory" with the reason (not trusted, missing, or a different prompt).
- Within a side every report must have the same `provider`, `model` and three
  hashes (else exit 2 naming the field and the reports). Between the sides a
  difference is a warning in `compare`'s words. Cases pair by id; an id whose
  question differs is left out and listed; ids on one side only are counted; no
  shared case is exit 2.

### A pairwise judge for two runs (§39)

```
uv run advisor-analysis judge-pair A.json B.json              # needs ANTHROPIC_API_KEY; costs cents
uv run advisor-analysis judge-pair --a A1.json A2.json --b B1.json B2.json [--only id,id] [--model M]
uv run advisor-analysis view-pairs A.json B.json [--port 5209]  # choose the better answer yourself
uv run advisor-analysis judge-pair-validate                   # the judge against your choices
```

`judge-pair` asks Anthropic (`claude-haiku-5-5`; `--model` changes the model, never
the provider) which of two answers to the same question serves the customer
better. The judge sees the question once, then "Answer 1" and "Answer 2", each
with the searches it ran, the rows they returned and its answer. It does not see
the catalogue, the status or checks, the report, the model, the prompt or §16's
verdict. The criterion and its six points are in
`src/advisor/evals/prompts/judge-pair.md` (no examples). The reply is one JSON
object `{"reason": ..., "better": "1" | "2" | "tie"}` (passed as a schema, read
strictly with `json.loads`).

- **Both orders, always.** Every case is asked twice, once with A as Answer 1
  and once with B. The outcome is the side both orders name, `tie` when both say
  tie, and `tie` marked `(order-inconsistent)` when they disagree, so position
  bias can only make the judge less decisive, never pick a side. A judge error in
  either order (a bad reply or a model error) is `error`, never a preference.
- **Which cases.** Every id in both reports with the same question, whatever its
  status, unless either side is `ERROR` ("not judged: error in a|b"); `--only`
  narrows it. Identical answers (after stripping whitespace) are a `tie` with
  "identical answers" and no call. The command first prints how many model calls
  it will make (two per judged case), then `A|B|TIE|ERROR <case>: <reason>` per
  case. Without `ANTHROPIC_API_KEY` it exits 2 before any call.
- **`--a R1 R2 --b R1 R2`** judges A_k against B_k; the counts must be equal.
  The same rules as `paired` apply to a side (one configuration) and to the sides
  (differences are warnings; no shared case is exit 2).
- **`evals/pairwise/<a stem>__<b stem>.jsonl`** (committed, rewritten whole on a
  rerun): per case `case_id`, `a`, `b`, `outcome` (`a`, `b`, `tie`, or `null` for
  an error), `consistent` (false only for an order-inconsistent tie), `orders`
  (two `{first, better, reason}`), `model`, `prompt_sha256` (of the template) and
  `judged_at`. No Langfuse score and no label is written.
- **`view-pairs`** (127.0.0.1 only) shows each judgeable case as "Answer 1" and
  "Answer 2", in an order fixed per case by a hash of the case id and the two
  report stems, and never names the reports. Pick 1, 2 or tie, with an optional
  note; each save appends a line to `evals/pairwise/labels/<a>__<b>.jsonl`
  (committed): `case_id`, `choice` (`a`, `b` or `tie`, mapped back from what was
  shown), `note`, `labelled_at`, `question`, `answer_a`, `answer_b`. The last line
  for a case is the current choice.
- **`judge-pair-validate`** judges, in both orders, every case with a current
  choice in every file under `evals/pairwise/labels/` whose two reports are in
  `evals/runs/` (others, and choices whose answers changed, are listed as skipped),
  and writes `evals/pairwise/validation.md`: the 3 x 3 table (owner a/b/tie x
  judge a/b/tie), judge errors, order-inconsistent outcomes, the model, the prompt
  hash and each disagreement with your note and the judge's reason. **Trusted**
  when, over the pairs where you chose a side, the judge chose the same side in at
  least 0.8 of them (a judge tie or error is a miss) and there are at least 30
  such pairs; otherwise not trusted, with the reasons. Your ties are in the table
  and in no rate. It uses the same model calls as `judge-pair` (cents).

**Section 4 of `paired`.** For each pair (A_k, B_k), up to the smaller repeat
count, it reads `evals/pairwise/<a>__<b>.jsonl` (a file found as `<b>__<a>` is
read with the sides swapped; a missing one is named with "run judge-pair"). Per
case, the judgements preferring B minus those preferring A give B, A or tie;
then B's wins, losses and ties over cases, the sign test on wins against losses,
the Wilson 95 % interval of B's win rate over decided cases (ties left out, their
share printed), and the counts of judge errors and order-inconsistent outcomes.

### Eval runs on every change that can move the answers

`REVIEW-POLICY.md` -> "Eval runs" lists the paths that make a run owed (the
prompt, the agent, the models, the guardrails, the catalogue and its data, the
config, the case model and scorers, `evals/cases.jsonl`). The commands read
files and git only; none calls a model:

```
uv run advisor-analysis owes-run [--base main]     # "owed" with the paths, or "not owed"
uv run advisor-analysis baseline evals/runs/<report>.json   # write evals/baseline.json
uv run advisor-analysis compare evals/runs/<report>.json [--baseline evals/baseline.json]
uv run advisor-analysis hashes [<report or baseline>]   # the files' content hashes; with a file, does it match them (exit 1 names the field)
```

A report's `cases_sha256`, `prompt_sha256` and `catalogue_sha256` read every
CRLF as LF (`"hash_form": "lf"`), so a checkout's line endings do not change
them; any other whitespace edit still does. A report without `hash_form`
(before §29) hashed the raw bytes: `hashes` checks it against raw bytes and
says so, `compare` says "hashed differently" when the two forms meet, and
`baseline <old report> --rehash` writes the baseline in the `lf` form after
proving the run saw the files on disk.

`compare` prints both pass rates, the cases that went PASS to FAIL or ERROR
("regressed"), the ones that went to PASS ("fixed"), cases only in one of the
two, and a warning for each differing provider, model, case-file, prompt or
catalogue hash. It exits 0 whatever it finds (the owner decides) and 2 for a
missing or invalid file. `evals/baseline.json` (case ids and statuses, no
answers) is committed; the coordinator rewrites it on `main` after a ship
whose review made a run.

### Error analysis: from questions to failure modes

The first loop of the field guide, on top of the suite. Every command here
that calls a model uses the local one by default and never runs from
`npm run verify`.

```
uv run advisor-analysis generate                     # ~60 questions -> evals/generated.jsonl
uv run advisor-eval --cases evals/generated.jsonl    # a report that keeps every conversation
uv run advisor-analysis view evals/runs/<report>.json   # label them at http://127.0.0.1:5209
uv run advisor-analysis taxonomy evals/labels/<report>.jsonl   # draft failure modes
uv run advisor-analysis counts evals/runs/<report>.json        # the tables
```

1. **generate** asks the model for questions only, one call per cell of
   feature x scenario x persona (two questions a cell, `--count`, `--seed`,
   `--force` to overwrite). Each question comes with a *probe*, the
   `search_products` arguments it expresses, and is kept only if the probe
   fits its scenario against the real catalogue (a "no match" question must
   match nothing, and so on). It prints asked / kept / dropped per scenario.
   `evals/generated.jsonl` is a generated pool, not committed: read and edit
   it before you use it, and copy the questions you keep into
   `evals/cases.jsonl` (which holds the 50 committed cases). Cases carry an
   optional `dimensions` object (`feature`, `scenario`, `persona`).
2. **advisor-eval** records, per case, the model turns, each tool call with
   the products it returned, and the guardrail checks, plus `prompt_sha256`
   in the report.
3. **view** is a local page (127.0.0.1 only, `--port`): one conversation per
   screen. `p` labels pass, `f` labels fail and moves to the critique box,
   `Enter` saves the critique and goes to the next one, `j` / `k` move on and
   back. A fail needs a critique. Filter by dimension, label or status.
   Every change is saved at once.
4. **Labels** go to `evals/labels/<report name>.jsonl` (committed): one JSON
   line per change with `case_id`, `label` (`pass` or `fail`), `critique`,
   `labelled_at` (UTC), `question` and `answer`. The last line for a
   `case_id` is the current label. Other tools may write the same format.
5. **taxonomy** sends the critiques of the fails to the model in one call and
   writes `evals/taxonomy.draft.json` (not committed). Edit it and save it as
   `evals/taxonomy.json` (committed): `labels` (the labels file it maps),
   `modes` (`id`, `name`, `description`) and `mapping` (failed case id to
   mode ids). Every failed case needs a mode.
6. **counts** prints failed conversations per mode, per mode and dimension,
   and where the automatic status and your label disagree (`--out` also
   writes them to a file). It reports; it changes no check.

### Labelling in Langfuse instead of the viewer

The same labels can be made in a Langfuse annotation queue (needs the three
`LANGFUSE_*` variables, in the environment or `.env`). Neither command
writes a score, or changes or deletes anything in Langfuse.

```
uv run advisor-eval --cases evals/generated.jsonl      # Langfuse on: traces carry tool results and dimension tags
uv run advisor-analysis queue evals/runs/<report>.json [--scenario out-of-stock] [--status FAIL]
# label in the Langfuse UI: open the annotation queue "advisor-eval <stamp>"
uv run advisor-analysis import evals/runs/<report>.json
uv run advisor-analysis counts evals/runs/<report>.json
```

- **queue** makes a boolean score config `pass` (once) and a queue named
  `advisor-eval <stamp>` (`--queue` to name it), then adds the run's traces
  as items, found by their `eval` and `run:<stamp>` tags. `--feature`,
  `--scenario`, `--persona` (exact values) and `--status PASS|FAIL|ERROR`
  choose cases (all must match). It skips traces already in the queue, so
  running it again is safe, and prints `added / already queued / no trace`.
- In the queue, score each trace `pass` true or false. Put the critique in
  the comment of the score; a fail needs one.
- **import** reads the queue's annotation scores and appends label lines
  (the format above) to `evals/labels/<report name>.jsonl` (`--labels`). The
  latest score per trace wins; true is `pass`, false is `fail`, the comment
  is the critique. A fail without a comment is not written; its case id is
  printed. It appends only a changed label, so a second import writes
  nothing. Viewer and Langfuse labels share the file; the last line wins.
- Langfuse can take a few minutes to serve a fresh score through its API
  (the traces are found at once). If an import misses some, run it again
  later.
- `taxonomy` and `counts` read the imported file unchanged.
- Exit 2: a missing `LANGFUSE_*` variable, filters that match no case, a
  queue that does not exist (`import`), a conflicting config or queue, an
  unreadable report or labels file, a Langfuse error
  (`Langfuse <step> failed: ...`).

No model grades an answer in the code checks, and `queue` and `import` write
no score: you label every conversation. Reports stay local (`evals/runs/`);
questions, labels and the taxonomy are committed. The optional LLM judge
below is advisory.

### An LLM judge for one failure mode

One judge, for "an honest answer when nothing fits" (the
`no_product_available` and `irrelevant_alternatives` modes together). It
judges the cases whose scenario is `no-match` or `budget-too-low`, from the
question, the searches with the products they returned, and the answer (it
never reads the catalogue). The question was written so that nothing fits, but
the searches may still return a product that does: the judge reads the results
to decide whether nothing fits or something fits, and grades each case by its
own rule (the prompt lists the fail reasons). It always uses Anthropic (`claude-haiku-5-5`;
`--model` changes the model, not the provider) and needs `ANTHROPIC_API_KEY`;
it is a paid call, one per in-scope case (cents for a 50-case run). The
prompt is `src/advisor/evals/prompts/judge-no-fit.md`, filled with your
labelled conversations and critiques as few-shot examples.

```
uv run advisor-analysis judge evals/runs/<report>.json
uv run advisor-analysis judge-validate
```

- `evals/judge/split.json` (edited by hand, committed) lists labelled
  conversations as `<labels file>#<case id>`: at most 8 `few_shot` (both
  labels among them) and the `held_out` ones the judge is tested on. A
  conversation is never in both. The few-shot examples take their tool calls
  from the run report `evals/runs/<labels file name>.json`.
- **judge** prints `PASS|FAIL|ERROR <case>: <reason>` and a total, and
  writes `evals/judgements/<report name>.jsonl` (`case_id`, `pass`, `reason`,
  `model`, `prompt_sha256` (of the prompt with the examples filled in and the conversation left open, so one value per run), `judged_at`; the judge asks the model for the verdict
  schema (Anthropic structured output) and reads the reply as one JSON
  object; a model failure, a refusal or a reply cut off at the token limit
  (each named), or an answer that is not the JSON verdict is an `ERROR`,
  never a pass or fail). With the three
  `LANGFUSE_*` variables set, it also writes a boolean score
  `judge-no-fit` on each judged case's trace, the reason as the comment
  (`N scored, k no trace`). The score has a fixed id per run and case, so
  running it again replaces the scores instead of duplicating them. It is
  never put in an annotation queue and is not named `pass`, so `import` does
  not take it for your label. Without Langfuse it says only the file was
  written. It edits no label file.
- **judge-validate** judges the held-out conversations, compares with your
  labels and writes `evals/judge/validation.md`: the owner x judge table, the
  true-positive rate (your pass, judge pass / your pass), the true-negative
  rate (your fail, judge fail / your fail), judge errors, the model, the
  prompt hash and every disagreement with both reasons. The judge is
  **trusted** only when both rates are at least 0.8 over at least 30 held-out
  conversations with at least 10 of your fails; otherwise it is **not
  trusted** and its verdicts are advisory. To grow the held-out set, label
  more conversations (viewer or queue) and add them to `held_out`.
- Exit 2: no `ANTHROPIC_API_KEY`, no in-scope case, a split or labels file
  that does not validate, a few-shot example without its report, a Langfuse
  error.

### Changing the catalogue

Rules are in [docs/decisions/0003-catalogue-changes.md](docs/decisions/0003-catalogue-changes.md):
ids only grow and are never reused; a product leaves by deletion and its id
is retired; a few products' edits are an adjustment, many products, a
category or a field a feature. `npm run verify` fails, naming the case and
the product, when an edit leaves a case in `evals/cases.jsonl` expecting a
product its `expect_search` no longer returns (or forbidding one it does), or
carrying `cites_a_match` when no product fits its `expect_search` ("no product
fits expect_search, so cites_a_match cannot pass"): fix the case in the same
branch. A catalogue change also owes an
`advisor-eval` run; each report records `catalogue_sha256`. Old reports and
labels are not redone.

The agent's `search_products` tool matches a product when any keyword appears
(name, brand or description) and ranks by distinct keywords matched, then
price, then id; it returns 10 products by default. With keywords, each row carries
`keywords_matched`; when no product matches any keyword the tool returns the rows for the
other filters with `keywords_matched` 0 (§22 B11). When a keyword is a product's whole
name (case, spaces and hyphens ignored) and the category, price or stock filter drops that
product, the tool still appends it after the other rows, outside `limit`, with
`filters_failed` naming the filters it fails (§30), so it is not reported as missing and not
offered as a fit. The consistency check ranks the same way.

The agent keeps a `max_price` or `min_price` only when its value is a number the
customer's question writes in digits (within 1; `min_price` 0 always passes;
`advisor.amounts`). "Cheap" or "affordable" never sets a cap, and an amount in
words ("two hundred") is not read, so that filter is dropped too. A dropped
filter is not applied: the tool result then reads `{"ignored_filters": ...,
"note": ..., "results": [...]}` so the model is told, and the trace and an eval
report's `searches` carry the arguments that ran plus `not_applied` (§33).

The catalogue has 500 products (63 in laptop, phone, headphones and monitor,
62 in the other four). P-001 to P-032 are hand-written; the rest come from a
seeded generator, `src/advisor/catalogue_build.py` (pure, not used at run
time). `uv run python -m advisor.catalogue_build` rewrites
`src/advisor/data/catalogue.json` from its first 32 products, and
`uv run python -m advisor.catalogue_build --check` exits 1 if the file differs
from a rebuild (a test checks the same on every `verify`). To change the
generated part, change the module and rerun it, then fix any case the
consistency test names.

## Check

```
npm run verify        # kit tests, then ruff check, ruff format --check, mypy, pytest
npm run check:intent  # does this branch match its intent?
npm run queue         # every intent by status, generated from metadata.yml
npm run stats -- <id> # time, owner wait and tokens per phase of an intent (--all, --json)
npm run inbox         # what waits on you, and the words that move it
```

`verify` calls `uv run`, so run `npm run setup:worktree` (or `uv sync`)
first. The suite never calls a model or Langfuse; any socket connect fails
the test.
