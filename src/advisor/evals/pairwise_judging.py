"""`advisor-analysis judge-pair` (§39): the I/O around `pairwise.py`.

Files, the model client and the clock are here; the prompt, the parsing and the order maths
are in `pairwise`. The judge is Anthropic only, through `judging._client`: `--model` may
change the model, never the provider, and the key is checked before any call. It writes no
Langfuse score and no label.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

from advisor.evals import judging, paired, paired_command, pairwise
from advisor.evals.judge import JudgeError
from advisor.evals.paired_command import InputError
from advisor.evals.report import ReportError, parse_report
from advisor.models.base import Message, ModelClient, ModelError

DEFAULT_PAIRWISE_DIR = paired_command.DEFAULT_PAIRWISE_DIR

ClientFactory = Callable[..., ModelClient]
_WORD = {"a": "A", "b": "B", "tie": "TIE"}


def ask(client: ModelClient, prompt: str) -> pairwise.PairVerdict | JudgeError:
    """One order: the reply read strictly; a `ModelError` is a judge error (B6)."""
    try:
        reply = client.complete("", [Message("user", prompt)], [], schema=pairwise.PAIR_SCHEMA)
    except ModelError as e:
        return JudgeError(str(e))
    return pairwise.parse_pair(reply.text or "")


def judge_case(client: ModelClient, case: pairwise.PairCase, text: str) -> pairwise.Outcome:
    """B7, B8: both orders, or the identical-answers tie with no call."""
    if case.identical:
        return pairwise.identical_outcome()
    first = ask(client, pairwise.build_prompt(case, a_first=True, text=text))
    second = ask(client, pairwise.build_prompt(case, a_first=False, text=text))
    return pairwise.outcome(first, second)


def outcome_line(case_id: str, result: pairwise.Outcome) -> str:
    """B9: `A|B|TIE|ERROR <case>: <reason>`, `(order-inconsistent)` when the orders disagree."""
    word = "ERROR" if result.outcome is None else _WORD[result.outcome]
    line = f"{word} {case_id}: {result.reason}"
    return line if result.consistent else f"{line} (order-inconsistent)"


def pair_line(
    case_id: str,
    a: str,
    b: str,
    result: pairwise.Outcome,
    model: str,
    sha: str,
    when: datetime,
) -> str:
    """B10: one line of `evals/pairwise/<a>__<b>.jsonl`."""
    return json.dumps(
        {
            "case_id": case_id,
            "a": a,
            "b": b,
            "outcome": result.outcome,
            "consistent": result.consistent,
            "orders": [
                {"first": o.first, "better": o.better, "reason": o.reason} for o in result.orders
            ],
            "model": model,
            "prompt_sha256": sha,
            "judged_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        ensure_ascii=False,
    )


def parse_pair_lines(text: str) -> list[dict[str, Any]]:
    rows = []
    for line in text.splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def load_side(paths: Sequence[Path]) -> paired.Side:
    side: list[tuple[str, dict[str, Any]]] = []
    for path in paths:
        try:
            report = parse_report(paired_command.read_text(path))
        except ReportError as e:
            raise InputError(f"{path}: {e}") from e
        side.append((path.stem, report))
    return side


def run_judge_pair(
    *,
    a: Sequence[Path],
    b: Sequence[Path],
    only: Sequence[str] | None,
    pairwise_dir: Path,
    model: str | None,
    env: Mapping[str, str] | None,
    client_factory: ClientFactory,
    now: Callable[[], datetime],
    say: Callable[[str], None],
    err: TextIO,
) -> int:
    """B9-B10. Exit 0 when it ran, 1 when a file cannot be written, 2 on bad input or no key."""
    try:
        return _run(
            a=a,
            b=b,
            only=only,
            pairwise_dir=pairwise_dir,
            model=model,
            env=env,
            client_factory=client_factory,
            now=now,
            say=say,
            err=err,
        )
    except (InputError, judging.InputError, paired.PairedError) as e:
        print(e, file=err)
        return 2


def _run(
    *,
    a: Sequence[Path],
    b: Sequence[Path],
    only: Sequence[str] | None,
    pairwise_dir: Path,
    model: str | None,
    env: Mapping[str, str] | None,
    client_factory: ClientFactory,
    now: Callable[[], datetime],
    say: Callable[[str], None],
    err: TextIO,
) -> int:
    if len(a) != len(b):
        raise InputError(
            f"--a names {len(a)} report(s) and --b names {len(b)}: the sides need the same count"
        )
    client, model_name = judging._client(env, model, client_factory)  # no call before this passes
    side_a, side_b = load_side(a), load_side(b)
    paired.side_check(side_a, "a")
    paired.side_check(side_b, "b")
    warnings = paired.between_warnings(side_a, side_b)
    wanted = set(only) if only else None
    plan: list[tuple[str, str, list[pairwise.PairCase], list[str]]] = []
    for (name_a, report_a), (name_b, report_b) in zip(side_a, side_b, strict=True):
        paired.pair_cases([(name_a, report_a)], [(name_b, report_b)])  # B21: some shared case
        if wanted is not None:
            known = {c["id"] for c in report_a["cases"]} | {c["id"] for c in report_b["cases"]}
            unknown = sorted(wanted - known)
            if unknown:
                raise InputError(f"--only names case(s) in neither report: {', '.join(unknown)}")
        cases, skipped = pairwise.select_cases(
            report_a, report_b, sorted(wanted) if wanted else None
        )
        plan.append((name_a, name_b, cases, skipped))
    template = pairwise.template()
    sha = pairwise.template_sha256(template)
    calls = sum(2 for _, _, cases, _ in plan for c in cases if not c.identical)
    say(f"{calls} model call(s) to make")
    for w in warnings:
        say(f"warning: {w}")
    for k, (name_a, name_b, cases, skipped) in enumerate(plan, start=1):
        if len(plan) > 1:
            say(f"pair {k}: {name_a} (a) against {name_b} (b)")
        lines: list[str] = []
        tally = {"a": 0, "b": 0, "tie": 0, "error": 0, "inconsistent": 0}
        for case in cases:
            result = judge_case(client, case, template)
            say(outcome_line(case.case_id, result))
            tally["error" if result.outcome is None else result.outcome] += 1
            tally["inconsistent"] += 0 if result.consistent else 1
            lines.append(pair_line(case.case_id, name_a, name_b, result, model_name, sha, now()))
        for line in skipped:
            say(line)
        say(
            f"judged {len(cases)}: {tally['a']} A, {tally['b']} B, {tally['tie']} tie "
            f"({tally['inconsistent']} order-inconsistent), {tally['error']} error"
        )
        target = pairwise_dir / f"{name_a}__{name_b}.jsonl"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            # B10: rewritten whole, so a rerun replaces the file.
            text = "\n".join(lines) + "\n" if lines else ""
            target.write_text(text, encoding="utf-8", newline="\n")
        except OSError as e:
            print(f"Could not write {target}: {e.strerror or e}", file=err)
            return 1
        say(f"wrote {len(lines)} line(s) to {target}")
    return 0


def run_validate_pairs(
    *,
    labels_dir: Path,
    runs_dir: Path,
    out_path: Path,
    model: str | None,
    env: Mapping[str, str] | None,
    client_factory: ClientFactory,
    say: Callable[[str], None],
    err: TextIO,
) -> int:
    """B12: judge every owner-chosen pair whose reports are in `runs_dir`; write `validation.md`."""
    try:
        client, model_name = judging._client(env, model, client_factory)  # key before any call
        template = pairwise.template()
        rows: list[pairwise.PairRow] = []
        skipped: list[str] = []
        files = sorted(labels_dir.glob("*.jsonl")) if labels_dir.is_dir() else []
        for file in files:
            rows_before = len(rows)
            _validate_file(file, runs_dir, client, template, rows, skipped, say)
            say(f"{file.name}: {len(rows) - rows_before} pair(s) judged")
    except (InputError, judging.InputError) as e:
        print(e, file=err)
        return 2
    for line in skipped:
        say(f"skipped {line}")
    text = pairwise.validation_markdown(
        rows,
        model=model_name,
        prompt_sha256=pairwise.template_sha256(template),
        skipped=skipped,
    )
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
    except OSError as e:
        print(f"Could not write {out_path}: {e.strerror or e}", file=err)
        return 1
    trusted = pairwise.pair_agreement(rows).trusted
    say(f"{'trusted' if trusted else 'not trusted'}: wrote {out_path}")
    return 0


def _validate_file(
    file: Path,
    runs_dir: Path,
    client: ModelClient,
    template: str,
    rows: list[pairwise.PairRow],
    skipped: list[str],
    say: Callable[[str], None],
) -> None:
    stem_a, sep, stem_b = file.stem.partition("__")
    if not sep or not stem_a or not stem_b:
        skipped.append(f"{file.name}: the name is not <a>__<b>.jsonl")
        return
    reports: list[dict[str, Any]] = []
    for stem in (stem_a, stem_b):
        path = runs_dir / f"{stem}.json"
        if not path.is_file():
            skipped.append(f"{file.name}: report {stem}.json is not in {runs_dir}")
            return
        try:
            reports.append(parse_report(paired_command.read_text(path)))
        except ReportError as e:
            raise InputError(f"{path}: {e}") from e
    try:
        labels = pairwise.parse_pair_labels(paired_command.read_text(file))
    except pairwise.PairLabelError as e:
        raise InputError(f"{file}: {e}") from e
    cases = {c.case_id: c for c in pairwise.select_cases(reports[0], reports[1])[0]}
    for case_id, label in labels.items():
        ref = f"{file.stem}#{case_id}"
        case = cases.get(case_id)
        if case is None:
            skipped.append(f"{ref}: the case is not judgeable in the two reports")
        elif (label.answer_a, label.answer_b) != (case.answer_a, case.answer_b):
            skipped.append(f"{ref}: the answers differ from the ones the owner chose between")
        else:
            result = judge_case(client, case, template)
            say(outcome_line(ref, result))
            rows.append(
                pairwise.PairRow(
                    ref,
                    label.choice,
                    label.note,
                    result.outcome,
                    result.consistent,
                    result.reason,
                )
            )
