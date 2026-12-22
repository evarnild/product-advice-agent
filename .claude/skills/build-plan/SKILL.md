---
name: build-plan
description: Draft or revise the plan (intents/<id>-<slug>/plan.md) for an accepted product-advice-agent feature, fix or refactor, stamped as made by this skill. Use after spec_accepted (feature) or intent_accepted (fix, refactor) is recorded, or when a review sends its plan back. Invoke as /build-plan <id>.
metadata:
  owner: eric.varnild
  version: 0.5.0
  scope: repository
  status: experimental
  review-tier: reviewed
  ported-from: heraklios/build-plan@0.2.0
---

# /build-plan — draft and validate an intent's plan

Follow `intents/README.md` → "Drafting an artefact" for everything the three
drafting skills share. This file adds only what is the plan's own. It is not
Claude Code's plan mode, and it writes `plan.md` in the intent's folder.

Stamp: `<!-- generated-by: product-advice-agent/build-plan@0.5.0 -->` as the first line
of `plan.md`.

## Who drafts

The coordinator does not read the codebase inline to draft plan.md. It spawns
`product-advice-agent-plan` with the `Agent` tool and a description beginning `§<id> plan`
(that prefix is what `npm run stats` books to the plan phase). The brief is
the intent id, the `main` hash and what is already known (the owner's answers,
prior decisions). The hand-off rules (one file, scratch folder, no commit, no
gate, the reply) are in that agent's definition, `.claude/agents/product-advice-agent-plan.md`;
this file says how to draft. The agent runs on Sonnet; pass a `model` for a plan that must judge a self-contradicting intent.

Before spawning, run `git status --short` and keep the output (the snapshot):
the checkout may already hold unrelated untracked files, and a new file does
not show in `git diff --stat`. After the agent returns, run
`git status --short` and `git diff --stat` and compare with the snapshot.
Confirm that only `plan.md` is new or changed and that `metadata.yml` is
untouched; if anything else changed, discard it and report. Then read the draft as the steps
below say.

The check is a backstop, not a fence: the agent's `Bash` can write anywhere, and
writes to gitignored paths (`.env`, `CLAUDE.local.md`) or outside the checkout
do not show in `git status`, and neither does a further change to a file that was
already dirty or untracked when the snapshot was taken.

## 1. Check the preconditions, and stop if one fails

Read `intents/<id>-*/metadata.yml`. Stop and say which is missing if:

- `type` is adjustment or experiment (neither has a plan);
- the gate before the plan is not recorded: `spec_accepted` for a feature,
  `intent_accepted` for a fix or refactor.

## 2. Read first

- the intent, and the spec for a feature;
- `intents/_templates/plan.md`;
- `REVIEW-POLICY.md`: tiers, live checks, the review passes;
- every file, symbol and line the plan will rely on, on current `main`.

## 3. No design point decided here

A gap at plan time means the spec (or, for a fix or refactor, the intent) is
incomplete or wrong. Write each as a **G<n>** item under `### Gaps` in
`## Decisions` (the template's form: the B, AC or subtask it decides, the
options `a) … · b) …`, and a `Recommend <letter>: <reason>` line). Finish the
plan with the lines that depend on a gap marked *(G<n>)* and written as if the
recommendation is taken, report, and stop: do not decide a design point here.
When the agent does the drafting, it writes the gaps the same way and this
stop is its `INCOMPLETE:` reply, which names them.

## 4. Write `plan.md` from the template

Start with the preamble, then these headings, in this order, as
`intents/_templates/plan.md` has them:

- `## Decisions`: the "What you decide" line, `### Gaps`, `### Weak points`,
  `### Answers and amendments` ("None" when empty);
- `## Goal`;
- `## Risks`: the bug classes `REVIEW-POLICY.md` pass 9 names for this repo,
  tests that pass whatever the code does, stale line citations, a lint cap
  once there is one, plus anything specific;
- `## Verified against the codebase`: "Re-read on `main` at `<hash>`", then
  `path:line — what is there (S<n>)` for each reliance a subtask or test
  cites; an entry no subtask uses is dropped;
- `## Where this goes` (between Verified and Subtasks): modules touched, new
  modules each with a one-sentence job, why there against
  `docs/architecture.md`, and any `budget: <path> +<n>: <reason>` line a file
  over the size limit needs (`scripts/size-budget-lib.mjs`, at most +50 per
  intent). Review pass 10 judges it;
- `## Subtasks`: opening with the standard **0** (re-read every Verified entry
  on the branch's base; note a moved line in `## Progress`; a changed meaning
  stops), then each subtask committable with `npm run verify` green;
- `## Tests`: for each behavioural line, the test that would fail if it were
  mutated; for a fix, the failing-first test;
- `## Validation`: `npm run verify`, `npm run check:intent`, any
  end-to-end suite the paths call for, and one `Live check:` line, `owed (rule <1|2|3>)`
  with draft steps each tagged `agent`, `agent, owner judges` or `owner only —
  <reason>`, or `not owed — <reason>`;
- `## Assumptions I made`;
- `## Progress`: the marker, left empty.

## 5. Validate

- every spec B and AC (feature), or intent outcome (fix, refactor), maps to
  a subtask and a test or check;
- every `path:line` was read at the recorded commit, and carries a subtask
  tag that exists;
- subtask 0 is there;
- no subtask needs a gate that is not recorded.

## 6. Report

If the plan found a hard prerequisite (this intent cannot be built correctly
until another is merged), add it to `blocked_by:` in `metadata.yml` as
`<id>    <reason>` (not a gate; related work stays in `links:`) and say so here (the agent reports a prerequisite; the coordinator writes
`blocked_by:`).
Name the folder, the weak points, and the next step: "approve by setting
`plan_approved: <stamp>` in metadata.yml, or say yes".
