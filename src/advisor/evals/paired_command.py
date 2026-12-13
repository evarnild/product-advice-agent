"""`advisor-analysis paired` (§39): the files around `paired.py`. No model, no network.

Reads run reports, judgement files and validation files; prints the report, and writes it
to `--out` only when asked. Exit 0 after printing, 2 on bad input.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from advisor.evals import paired
from advisor.evals.baseline import BaselineError, check_baseline
from advisor.evals.report import ReportError, parse_report

DEFAULT_RUNS_DIR = Path("evals") / "runs"
DEFAULT_BASELINE = Path("evals") / "baseline.json"
DEFAULT_JUDGEMENTS_DIR = Path("evals") / "judgements"
DEFAULT_JUDGE_VALIDATION = Path("evals") / "judge" / "validation.md"
DEFAULT_PAIRWISE_DIR = Path("evals") / "pairwise"
DEFAULT_PAIRWISE_VALIDATION = DEFAULT_PAIRWISE_DIR / "validation.md"
BASELINE_WORD = "baseline"


class InputError(Exception):
    """A file or option is missing or invalid (exit 2)."""


@dataclass(frozen=True)
class PairedPaths:
    runs_dir: Path = DEFAULT_RUNS_DIR
    baseline: Path = DEFAULT_BASELINE
    judgements_dir: Path = DEFAULT_JUDGEMENTS_DIR
    pairwise_dir: Path = DEFAULT_PAIRWISE_DIR
    judge_validation: Path = DEFAULT_JUDGE_VALIDATION
    pairwise_validation: Path = DEFAULT_PAIRWISE_VALIDATION


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"Cannot read {path}: {e.strerror or e}") from e
    except UnicodeDecodeError as e:
        raise InputError(f"{path} is not valid UTF-8") from e


def read_optional(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as e:
        raise InputError(f"Cannot read {path}: {e.strerror or e}") from e
    except UnicodeDecodeError as e:
        raise InputError(f"{path} is not valid UTF-8") from e


def resolve_side(arguments: list[Path], paths: PairedPaths) -> paired.Side:
    """B19: `baseline` stands for the report the baseline's `source` names, in `runs_dir`."""
    side: list[tuple[str, dict[str, Any]]] = []
    for argument in arguments:
        if argument == Path(BASELINE_WORD):
            try:
                raw = check_baseline(json.loads(read_text(paths.baseline)))
            except (json.JSONDecodeError, BaselineError) as e:
                raise InputError(f"{paths.baseline}: {e}") from e
            source = raw.get("source")
            if not isinstance(source, str) or not source:
                raise InputError(f"{paths.baseline} names no source report")
            target = paths.runs_dir / source
            if not target.is_file():
                raise InputError(f"the baseline's source report {source} is not in evals/runs/")
        else:
            target = argument
        try:
            report = parse_report(read_text(target))
        except ReportError as e:
            raise InputError(f"{target}: {e}") from e
        side.append((target.stem, report))
    return side


def read_jsonl(path: Path) -> list[dict[str, Any]] | None:
    """The JSON object per line, or None when the file is missing."""
    text = read_optional(path)
    if text is None:
        return None
    rows: list[dict[str, Any]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"{path} line {number}: not valid JSON ({e.msg})") from e
        if not isinstance(row, dict):
            raise InputError(f"{path} line {number}: expected an object")
        rows.append(row)
    return rows


def _pair_files(
    side_a: paired.Side, side_b: paired.Side, paths: PairedPaths
) -> list[paired.PairFile]:
    """B18.4: `<a>__<b>.jsonl` for each (A_k, B_k); the reverse name is read swapped."""
    files: list[paired.PairFile] = []
    for (name_a, _), (name_b, _) in zip(side_a, side_b, strict=False):
        rows = read_jsonl(paths.pairwise_dir / f"{name_a}__{name_b}.jsonl")
        if rows is not None:
            files.append(paired.PairFile(name_a, name_b, rows))
            continue
        rows = read_jsonl(paths.pairwise_dir / f"{name_b}__{name_a}.jsonl")
        files.append(paired.PairFile(name_a, name_b, rows, swapped=rows is not None))
    return files


def run_paired(
    *,
    a: list[Path],
    b: list[Path],
    out_path: Path | None,
    paths: PairedPaths,
    say: Callable[[str], None],
    err: TextIO,
) -> int:
    """B15: print the report; 0 after printing, 2 on bad input. It calls no model."""
    try:
        side_a, side_b = resolve_side(a, paths), resolve_side(b, paths)
        judgements: dict[str, list[dict[str, Any]] | None] = {}
        for name, _ in (*side_a, *side_b):
            judgements[name] = read_jsonl(paths.judgements_dir / f"{name}.jsonl")
        hashes = sorted(
            {
                str(r["prompt_sha256"])
                for rows in judgements.values()
                for r in rows or []
                if r.get("prompt_sha256")
            }
        )
        trust = paired.trust_label(read_optional(paths.judge_validation), hashes)
        pair_files = _pair_files(side_a, side_b, paths)
        pair_hashes = sorted(
            {
                str(r["prompt_sha256"])
                for f in pair_files
                for r in f.rows or []
                if r.get("prompt_sha256")
            }
        )
        pair_trust = paired.trust_label(read_optional(paths.pairwise_validation), pair_hashes)
        ids = paired.pair_cases(side_a, side_b).ids
        text = paired.paired_text(
            side_a,
            side_b,
            judgements=judgements,
            judge_trust=trust,
            pairwise=paired.section_pairwise(side_a, side_b, ids, pair_files, pair_trust),
        )
    except (InputError, paired.PairedError) as e:
        print(e, file=err)
        return 2
    say(text.rstrip("\n"))
    if out_path is not None:
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8", newline="\n")
        except OSError as e:
            print(f"Could not write {out_path}: {e.strerror or e}", file=err)
            return 2
    return 0
