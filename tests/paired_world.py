"""A temp tree for `advisor-analysis paired` tests: reports, judgements, validation files."""

import io
import json
from pathlib import Path

from advisor.evals.analysis import main


def report(statuses, questions=None, answers=None, **extra):
    """A run report; `statuses` maps case id -> PASS/FAIL/ERROR."""
    r = {
        "provider": "ollama",
        "model": "m",
        "cases_sha256": "c",
        "prompt_sha256": "p",
        "catalogue_sha256": "k",
        "hash_form": "lf",
        "cases": [
            {
                "id": i,
                "question": (questions or {}).get(i, f"question {i}"),
                "answer": (answers or {}).get(i, f"answer {i}"),
                "status": s,
                "tools": [],
            }
            for i, s in statuses.items()
        ],
    }
    r.update(extra)
    return r


class World:
    def __init__(self, root: Path):
        self.root = root
        self.runs = root / "runs"
        self.judgements = root / "judgements"
        self.pairwise = root / "pairwise"
        self.runs.mkdir()
        self.judgements.mkdir()
        self.pairwise.mkdir()
        self.baseline = root / "baseline.json"
        self.judge_validation = root / "judge-validation.md"
        self.pairwise_validation = self.pairwise / "validation.md"

    def add_report(self, name, statuses, **kw):
        path = self.runs / f"{name}.json"
        path.write_text(json.dumps(report(statuses, **kw)), encoding="utf-8")
        return path

    def add_judgements(self, name, verdicts, prompt="PH"):
        rows = [
            {
                "case_id": i,
                "pass": v,
                "reason": "r",
                "model": "m",
                "prompt_sha256": prompt,
                "judged_at": "2026-12-13T00:00:00Z",
            }
            for i, v in verdicts.items()
        ]
        (self.judgements / f"{name}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
        )

    def add_pairwise(self, file_a, file_b, outcomes, prompt="PW", consistent=None):
        """`evals/pairwise/<file_a>__<file_b>.jsonl`; `outcomes` maps case id to a/b/tie/None."""
        rows = [
            {
                "case_id": i,
                "a": file_a,
                "b": file_b,
                "outcome": o,
                "consistent": (consistent or {}).get(i, True),
                "orders": [],
                "model": "m",
                "prompt_sha256": prompt,
                "judged_at": "2026-12-13T00:00:00Z",
            }
            for i, o in outcomes.items()
        ]
        (self.pairwise / f"{file_a}__{file_b}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
        )

    def add_validation(self, path, verdict="trusted", prompt="PH"):
        text = (
            f"# Judge validation\n\n**Verdict: {verdict}.**\n\n"
            f"- Model: m\n- Prompt sha256: {prompt}\n"
        )
        Path(path).write_text(text, encoding="utf-8")

    def paired(self, a, b, *extra, command="paired"):
        argv = [
            command,
            "--a",
            *[str(self.runs / f"{n}.json") if n != "baseline" else n for n in a],
            "--b",
            *[str(self.runs / f"{n}.json") for n in b],
            "--runs-dir",
            str(self.runs),
            "--baseline",
            str(self.baseline),
            "--judgements-dir",
            str(self.judgements),
            "--pairwise-dir",
            str(self.pairwise),
            "--judge-validation",
            str(self.judge_validation),
            "--pairwise-validation",
            str(self.pairwise_validation),
            *extra,
        ]
        out, err = io.StringIO(), io.StringIO()

        def no_model(*args, **kwargs):
            raise AssertionError("paired must not build a model client")

        code = main(argv, out=out, err=err, client_factory=no_model)
        return code, out.getvalue(), err.getvalue()

    def snapshot(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*"))
