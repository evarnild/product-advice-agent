"""The `advisor-analysis` command: generate | view | taxonomy | counts (§9), queue | import (§10),
judge | judge-validate (§16, in `judging`), paired | judge-pair | view-pairs |
judge-pair-validate (§39, in `paired_command` and `pairwise_judging`).

Files, the model client, the clock and stdout live here. The pure parts are in
`generate`, `coverage`, `labels`, `taxonomy` and `counts`; the viewer (the only
FastHTML code) is imported only by the `view` subcommand. `queue`, `import` and `judge` reach
Langfuse through `annotate.Annotations` (`judge` also writes the judge score);
`advisor.tracing` is imported only when one of them runs.

Exit codes: 0 done, 1 the work could not be done (model unreachable, nothing
kept, a draft that does not validate), 2 bad arguments or files, and for `queue`,
`import` and `judge` also a Langfuse error; `queue` and `import` also exit 2 on a missing
`LANGFUSE_*` variable, filters that match no case, and a queue that does not exist or
conflicts (`judge` without Langfuse writes the file only).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO

from advisor.catalogue import CatalogueError, load_catalogue
from advisor.config import ConfigError, load_env, load_settings
from advisor.evals import judging, paired_command, pairwise_judging
from advisor.evals import run as eval_run
from advisor.evals import taxonomy as tax
from advisor.evals.annotate import (
    AnnotationError,
    Annotations,
    case_traces,
    default_queue_name,
    labels_from_scores,
    plan_additions,
    report_stamp,
    select_cases,
)
from advisor.evals.baseline import (
    BaselineError,
    baseline_from,
    check_baseline,
    compare,
    content_check,
    format_comparison,
    owes_run,
    raw_sha256,
    rehash,
)
from advisor.evals.cases import CaseFileError, parse_cases
from advisor.evals.counts import counts_markdown
from advisor.evals.coverage import sample_cells
from advisor.evals.generate import case_lines, dumps_cases, generate, summary
from advisor.evals.labels import LabelFileError, parse_labels
from advisor.evals.pairwise import PairLabelError
from advisor.evals.report import STATUSES, ReportError, parse_report
from advisor.models import KNOWN_PROVIDERS, make_client
from advisor.models.base import (
    Message,
    ModelClient,
    ModelError,
    ModelNotAvailableError,
    ModelUnreachableError,
)

DEFAULT_GENERATED = Path("evals") / "generated.jsonl"
DEFAULT_LABELS_DIR = Path("evals") / "labels"
DEFAULT_TAXONOMY = Path("evals") / "taxonomy.json"
DEFAULT_DRAFT = Path("evals") / "taxonomy.draft.json"
DEFAULT_BASELINE = Path("evals") / "baseline.json"
LOCAL_HOST = "127.0.0.1"
DEFAULT_PORT = 5209

ServeFn = Callable[[Any, str, int], None]
AnnotationsFactory = Callable[[Mapping[str, str]], Annotations]

# The same three names as `advisor.tracing.REQUIRED_ENV` (a test compares them).
# Importing that constant would load `langfuse`, which only `queue`, `import` and `judge` may do.
_LANGFUSE_ENV = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST")


def _default_annotations_factory(env: Mapping[str, str]) -> Annotations:
    # Lazy on purpose: importing `advisor.tracing` loads langfuse (§10 B19).
    from advisor.tracing import make_annotations

    return make_annotations(env)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="advisor-analysis",
        description="Error analysis on top of the eval suite: questions, labels, failure modes.",
    )
    p.add_argument("--debug", action="store_true", help="show tracebacks")
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="write synthetic questions by dimension")
    g.add_argument("--out", type=Path, default=DEFAULT_GENERATED)
    g.add_argument("--count", type=int, default=60, help="questions to ask for (default 60)")
    g.add_argument("--seed", type=int, default=9, help="seed of the cell sample (default 9)")
    g.add_argument("--force", action="store_true", help="overwrite an existing file")

    v = sub.add_parser("view", help="label the conversations of a report in a local viewer")
    v.add_argument("report", type=Path)
    v.add_argument("--port", type=int, default=DEFAULT_PORT)
    v.add_argument("--labels", type=Path, default=None, help="default evals/labels/<report>.jsonl")

    vp = sub.add_parser(
        "view-pairs", help="choose the better of two runs' answers per case in a local page (§39)"
    )
    vp.add_argument("a", type=Path)
    vp.add_argument("b", type=Path)
    vp.add_argument("--port", type=int, default=DEFAULT_PORT)
    vp.add_argument(
        "--labels", type=Path, default=None, help="default evals/pairwise/labels/<a>__<b>.jsonl"
    )

    t = sub.add_parser("taxonomy", help="draft failure modes from the critiques of the fails")
    t.add_argument("labels", type=Path)
    t.add_argument("--out", type=Path, default=DEFAULT_DRAFT)

    c = sub.add_parser("counts", help="count failure modes and compare with the automatic checks")
    c.add_argument("report", type=Path)
    c.add_argument("--labels", type=Path, default=None, help="default evals/labels/<report>.jsonl")
    c.add_argument("--taxonomy", type=Path, default=DEFAULT_TAXONOMY)
    c.add_argument("--out", type=Path, default=None, help="also write the tables to this file")

    q = sub.add_parser("queue", help="put a run's traces in a Langfuse annotation queue")
    q.add_argument("report", type=Path)
    q.add_argument("--queue", default=None, help="queue name (default advisor-eval <run stamp>)")
    q.add_argument("--feature", default=None, help="only cases with this feature")
    q.add_argument("--scenario", default=None, help="only cases with this scenario")
    q.add_argument("--persona", default=None, help="only cases with this persona")
    q.add_argument("--status", choices=STATUSES, default=None, help="only cases with this status")

    i = sub.add_parser("import", help="turn a queue's Langfuse scores into label lines")
    i.add_argument("report", type=Path)
    i.add_argument("--queue", default=None, help="queue name (default advisor-eval <run stamp>)")
    i.add_argument("--labels", type=Path, default=None, help="default evals/labels/<report>.jsonl")

    b = sub.add_parser("baseline", help="write evals/baseline.json from a run report (§17)")
    b.add_argument("report", type=Path)
    b.add_argument("--out", type=Path, default=DEFAULT_BASELINE)
    b.add_argument(
        "--rehash",
        action="store_true",
        help="rewrite a pre-§29 report's hashes in the line-ending-free form, after proving "
        "the run saw the files on disk (§29)",
    )
    b.add_argument("--cases", type=Path, default=eval_run.DEFAULT_CASES, help="with --rehash")

    k = sub.add_parser("compare", help="compare a run report with the baseline; never blocks (§17)")
    k.add_argument("report", type=Path)
    k.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)

    h = sub.add_parser(
        "hashes", help="the content hashes of the files, checked against a run (§29)"
    )
    h.add_argument("file", type=Path, nargs="?", default=None, help="a run report or baseline")
    h.add_argument("--cases", type=Path, default=eval_run.DEFAULT_CASES)

    o = sub.add_parser("owes-run", help="does this branch's diff owe an eval run? (§17)")
    o.add_argument("--base", default="main", help="the branch to diff against (default main)")

    j = sub.add_parser("judge", help="judge a report's no-fit answers with the LLM judge (§16)")
    j.add_argument("report", type=Path)
    _judge_options(j)
    j.add_argument("--judgements-dir", type=Path, default=judging.DEFAULT_JUDGEMENTS_DIR)

    jv = sub.add_parser("judge-validate", help="measure the judge against the owner's labels")
    _judge_options(jv)
    jv.add_argument("--out", type=Path, default=judging.DEFAULT_VALIDATION)

    jp = sub.add_parser(
        "judge-pair", help="judge which of two runs' answers is better, per case, both orders (§39)"
    )
    jp.add_argument("a_report", nargs="?", type=Path, metavar="a", help="report A")
    jp.add_argument("b_report", nargs="?", type=Path, metavar="b", help="report B")
    jp.add_argument("--a", type=Path, nargs="+", default=None, help="reports of side A")
    jp.add_argument("--b", type=Path, nargs="+", default=None, help="reports of side B")
    jp.add_argument("--only", default="", help="comma-separated case ids to judge")
    jp.add_argument("--model", default=None, help="Anthropic model (default claude-haiku-5-5)")
    jp.add_argument("--pairwise-dir", type=Path, default=paired_command.DEFAULT_PAIRWISE_DIR)

    jpv = sub.add_parser(
        "judge-pair-validate", help="measure the pairwise judge against the owner's choices (§39)"
    )
    jpv.add_argument(
        "--labels-dir", type=Path, default=paired_command.DEFAULT_PAIRWISE_DIR / "labels"
    )
    jpv.add_argument("--runs-dir", type=Path, default=paired_command.DEFAULT_RUNS_DIR)
    jpv.add_argument("--out", type=Path, default=paired_command.DEFAULT_PAIRWISE_VALIDATION)
    jpv.add_argument("--model", default=None, help="Anthropic model (default claude-haiku-5-5)")

    pa = sub.add_parser(
        "paired", help="paired statistics for two sides of eval runs; no model (§39)"
    )
    pa.add_argument(
        "--a", type=Path, nargs="+", required=True, help="reports of side A (or baseline)"
    )
    pa.add_argument(
        "--b", type=Path, nargs="+", required=True, help="reports of side B (or baseline)"
    )
    pa.add_argument("--out", type=Path, default=None, help="also write the text to this file")
    pa.add_argument("--runs-dir", type=Path, default=paired_command.DEFAULT_RUNS_DIR)
    pa.add_argument("--baseline", type=Path, default=paired_command.DEFAULT_BASELINE)
    pa.add_argument("--judgements-dir", type=Path, default=paired_command.DEFAULT_JUDGEMENTS_DIR)
    pa.add_argument("--pairwise-dir", type=Path, default=paired_command.DEFAULT_PAIRWISE_DIR)
    pa.add_argument(
        "--judge-validation", type=Path, default=paired_command.DEFAULT_JUDGE_VALIDATION
    )
    pa.add_argument(
        "--pairwise-validation", type=Path, default=paired_command.DEFAULT_PAIRWISE_VALIDATION
    )
    return p


def _judge_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--split", type=Path, default=judging.DEFAULT_SPLIT)
    p.add_argument("--model", default=None, help="Anthropic model (default claude-haiku-5-5)")
    p.add_argument("--labels-dir", type=Path, default=judging.DEFAULT_LABELS_DIR)
    p.add_argument("--runs-dir", type=Path, default=judging.DEFAULT_RUNS_DIR)


def labels_path_for(report: Path) -> Path:
    return DEFAULT_LABELS_DIR / f"{report.stem}.jsonl"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    client_factory: Callable[..., ModelClient] = make_client,
    out: TextIO | None = None,
    err: TextIO | None = None,
    now: Callable[[], datetime] = _utc_now,
    serve: ServeFn | None = None,
    annotations_factory: AnnotationsFactory | None = None,
) -> int:
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err

    def say(message: str) -> None:
        print(message, file=out)

    def fail(message: str, code: int) -> int:
        print(message, file=err)
        return code

    try:
        args = _parser().parse_args(list(sys.argv[1:] if argv is None else argv))
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    reconfigure = getattr(out, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="replace")

    def model_client() -> ModelClient | int:
        settings = load_settings(load_env(env))
        if settings.provider not in KNOWN_PROVIDERS:
            return fail(
                f"Unknown model provider '{settings.provider}'. "
                f"Known providers: {', '.join(KNOWN_PROVIDERS)}.",
                2,
            )
        api_key: str | None = None
        if settings.api_key_variable is not None:
            api_key = settings.api_key()
            if not api_key:
                return fail(
                    f"Missing {settings.api_key_variable}: set it in the environment or in .env.",
                    2,
                )
        base_url: str | None = None
        if settings.provider == "ollama":
            try:
                base_url = settings.ollama_url()
            except ConfigError as e:
                return fail(str(e), 2)
        return client_factory(settings.provider, settings.model, api_key=api_key, base_url=base_url)

    if args.command == "generate":
        if args.count < 1:
            return fail("--count must be at least 1", 2)
        if args.out.exists() and not args.force:
            return fail(f"{args.out} exists; use --force to overwrite it", 2)
        try:
            catalogue = load_catalogue()
        except CatalogueError as e:
            return fail(f"Catalogue error: {e}", 2)
        client = model_client()
        if isinstance(client, int):
            return client
        cells = sample_cells(args.count, args.seed)
        try:
            result = generate(cells, client, catalogue)
        except (ModelUnreachableError, ModelNotAvailableError) as e:
            return fail(str(e), 1)
        for line in summary(result):
            say(line)
        lines = case_lines(result)
        if not lines:
            return fail("No question was kept; nothing written.", 1)
        text = dumps_cases(lines)
        try:
            parse_cases(text, catalogue)  # what is written must be a valid case file
        except CaseFileError as e:  # a bug here, not the owner's input
            return fail(f"Internal error: the generated cases are invalid: {e}", 1)
        try:
            _write(args.out, text)
        except OSError as e:
            return fail(f"Could not write {args.out}: {e.strerror or e}", 1)
        say(f"wrote {len(lines)} questions to {args.out}")
        return 0

    if args.command == "view":
        labels = args.labels or labels_path_for(args.report)
        from advisor.evals.view import make_app
        from advisor.evals.view import serve as run_server

        try:
            app = make_app(args.report, labels, now)
        except OSError as e:
            return fail(f"Cannot read {e.filename or args.report}: {e.strerror or e}", 2)
        except (UnicodeDecodeError, ReportError, LabelFileError) as e:
            return fail(f"Cannot use {args.report} or {labels}: {e}", 2)
        say(f"serving http://{LOCAL_HOST}:{args.port} (labels: {labels}); Ctrl+C stops it")
        (serve or run_server)(app, LOCAL_HOST, args.port)
        return 0

    if args.command == "view-pairs":
        pair_labels = args.labels or (
            paired_command.DEFAULT_PAIRWISE_DIR / "labels" / f"{args.a.stem}__{args.b.stem}.jsonl"
        )
        from advisor.evals.view import make_pairs_app
        from advisor.evals.view import serve as run_pair_server

        try:
            pairs_app = make_pairs_app(args.a, args.b, pair_labels, now)
        except OSError as e:
            return fail(f"Cannot read {e.filename or args.a}: {e.strerror or e}", 2)
        except (UnicodeDecodeError, ReportError, PairLabelError) as e:
            return fail(f"Cannot use {args.a}, {args.b} or {pair_labels}: {e}", 2)
        say(f"serving http://{LOCAL_HOST}:{args.port} (choices: {pair_labels}); Ctrl+C stops it")
        (serve or run_pair_server)(pairs_app, LOCAL_HOST, args.port)
        return 0

    if args.command == "taxonomy":
        try:
            labels = parse_labels(args.labels.read_text(encoding="utf-8"))
        except OSError as e:
            return fail(f"Cannot read {args.labels}: {e.strerror or e}", 2)
        except (UnicodeDecodeError, LabelFileError) as e:
            return fail(f"Labels file error: {e}", 2)
        if not tax.failed(labels):
            return fail(f"No failed conversation in {args.labels}; nothing to draft.", 2)
        client = model_client()
        if isinstance(client, int):
            return client
        prompt = tax.build_prompt(labels)
        try:
            reply = client.complete("", [Message("user", prompt)], [])
        except (ModelUnreachableError, ModelNotAvailableError, ModelError) as e:
            return fail(str(e), 1)
        taxonomy, errors = tax.parse_draft(reply.text or "", labels, str(args.labels))
        if taxonomy is None:
            for error in errors:
                print(f"Draft rejected: {error}", file=err)
            return fail("The model's draft does not validate; nothing written.", 1)
        try:
            _write(args.out, tax.dumps(taxonomy))
        except OSError as e:
            return fail(f"Could not write {args.out}: {e.strerror or e}", 1)
        say(f"wrote {len(taxonomy.modes)} failure modes to {args.out}; edit it, then save it as")
        say(f"{DEFAULT_TAXONOMY} (it is committed; the draft is not)")
        return 0

    if args.command in ("judge", "judge-validate"):
        paths = judging.Paths(args.split, args.labels_dir, args.runs_dir)
        if args.command == "judge":
            return judging.run_judge(
                report_path=args.report,
                paths=paths,
                judgements_dir=args.judgements_dir,
                model=args.model,
                env=env,
                client_factory=client_factory,
                annotations_factory=annotations_factory or _default_annotations_factory,
                now=now,
                say=say,
                err=err,
            )
        return judging.run_validate(
            paths=paths,
            out_path=args.out,
            model=args.model,
            env=env,
            client_factory=client_factory,
            say=say,
            err=err,
        )

    if args.command == "judge-pair-validate":
        return pairwise_judging.run_validate_pairs(
            labels_dir=args.labels_dir,
            runs_dir=args.runs_dir,
            out_path=args.out,
            model=args.model,
            env=env,
            client_factory=client_factory,
            say=say,
            err=err,
        )

    if args.command == "judge-pair":
        a_side = [args.a_report] if args.a_report else (args.a or [])
        b_side = [args.b_report] if args.b_report else (args.b or [])
        positional = args.a_report is not None or args.b_report is not None
        if (positional and (args.a or args.b)) or not a_side or not b_side:
            return fail("name two reports (<a> <b>) or --a R.. --b R.., not both or neither", 2)
        return pairwise_judging.run_judge_pair(
            a=a_side,
            b=b_side,
            only=[i.strip() for i in args.only.split(",") if i.strip()] or None,
            pairwise_dir=args.pairwise_dir,
            model=args.model,
            env=env,
            client_factory=client_factory,
            now=now,
            say=say,
            err=err,
        )

    if args.command == "paired":
        return paired_command.run_paired(
            a=args.a,
            b=args.b,
            out_path=args.out,
            paths=paired_command.PairedPaths(
                args.runs_dir,
                args.baseline,
                args.judgements_dir,
                args.pairwise_dir,
                args.judge_validation,
                args.pairwise_validation,
            ),
            say=say,
            err=err,
        )

    if args.command in ("queue", "import"):
        return _annotation_command(
            args, env, annotations_factory or _default_annotations_factory, say, fail, err
        )

    if args.command in ("baseline", "compare", "owes-run", "hashes"):
        return _eval_run_command(args, say, fail)

    # counts
    labels_file = args.labels or labels_path_for(args.report)
    try:
        report = parse_report(args.report.read_text(encoding="utf-8"))
        labels = parse_labels(labels_file.read_text(encoding="utf-8"))
        raw = json.loads(args.taxonomy.read_text(encoding="utf-8"))
    except OSError as e:
        return fail(f"Cannot read {e.filename or args.report}: {e.strerror or e}", 2)
    except (UnicodeDecodeError, ReportError, LabelFileError, json.JSONDecodeError) as e:
        return fail(f"Input error: {e}", 2)
    taxonomy, errors = tax.parse_taxonomy(raw)
    if taxonomy is not None:
        errors = tax.validate(taxonomy, labels)
        if Path(taxonomy.labels).resolve() != labels_file.resolve():
            errors.append(f"the taxonomy maps {taxonomy.labels}, not {labels_file}")
    if taxonomy is None or errors:
        for error in errors:
            print(f"Taxonomy error: {error}", file=err)
        return 2
    text = counts_markdown(report, labels, taxonomy)
    say(text.rstrip("\n"))
    if args.out is not None:
        try:
            _write(args.out, text)
        except OSError as e:
            return fail(f"Could not write {args.out}: {e.strerror or e}", 1)
    return 0


def _changed_paths(base: str) -> list[str]:
    """The paths the current branch changed since it left `base` (git, from the cwd)."""
    done = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base}...HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if done.returncode != 0:
        raise OSError(done.stderr.strip() or f"git diff against {base} failed")
    return [line for line in done.stdout.splitlines() if line.strip()]


def _hash_files(cases: Path) -> dict[str, bytes]:
    """The bytes of the three files a run hashes, by report field (§29)."""
    return eval_run.content_files(cases.read_bytes())


def _hashes_command(
    args: argparse.Namespace,
    say: Callable[[str], None],
    fail: Callable[[str, int], int],
) -> int:
    """`hashes` (§29): the three files' content hashes, or a check of a run's against them."""
    try:
        files = _hash_files(args.cases)
    except OSError as e:
        return fail(f"Cannot read {e.filename or args.cases}: {e.strerror or e}", 2)
    lf = eval_run.content_hashes(files["cases_sha256"])
    if args.file is None:
        for key, value in lf.items():
            say(f"{key} {value}")
        return 0
    try:
        recorded = json.loads(args.file.read_text(encoding="utf-8"))
    except OSError as e:
        return fail(f"Cannot read {e.filename or args.file}: {e.strerror or e}", 2)
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return fail(f"Input error in {args.file}: {e}", 2)
    if not isinstance(recorded, dict):
        return fail(f"Input error in {args.file}: expected a JSON object", 2)
    raw = {key: raw_sha256(data) for key, data in files.items()}
    lines, ok = content_check(recorded, lf, raw)
    for line in lines:
        say(line)
    return 0 if ok else 1


def _eval_run_command(
    args: argparse.Namespace,
    say: Callable[[str], None],
    fail: Callable[[str, int], int],
) -> int:
    """`baseline`, `compare` and `owes-run` (§17): files and git only, no model."""
    if args.command == "owes-run":
        try:
            owed = owes_run(_changed_paths(args.base))
        except OSError as e:
            return fail(f"Cannot list the changes against {args.base}: {e}", 2)
        if not owed:
            say("not owed (no listed path changed)")
            return 0
        say("owed: the diff touches")
        for path in owed:
            say(f"  {path}")
        return 0

    if args.command == "hashes":
        return _hashes_command(args, say, fail)

    try:
        report = parse_report(args.report.read_text(encoding="utf-8"))
    except OSError as e:
        return fail(f"Cannot read {e.filename or args.report}: {e.strerror or e}", 2)
    except (UnicodeDecodeError, ReportError) as e:
        return fail(f"Input error: {e}", 2)

    if args.command == "baseline":
        if args.rehash:
            try:
                files = _hash_files(args.cases)
                report = rehash(report, files)
            except OSError as e:
                return fail(f"Cannot read {e.filename or args.cases}: {e.strerror or e}", 2)
            except BaselineError as e:
                return fail(f"Cannot rehash {args.report.name}: {e}", 2)
        text = json.dumps(baseline_from(report, args.report.name), indent=2) + "\n"
        try:
            _write(args.out, text)
        except OSError as e:
            return fail(f"Could not write {args.out}: {e.strerror or e}", 1)
        say(f"wrote {args.out} from {args.report.name} ({len(report['cases'])} cases)")
        return 0

    # compare
    try:
        baseline = check_baseline(json.loads(args.baseline.read_text(encoding="utf-8")))
    except OSError as e:
        return fail(f"Cannot read {e.filename or args.baseline}: {e.strerror or e}", 2)
    except (UnicodeDecodeError, json.JSONDecodeError, BaselineError) as e:
        return fail(f"Baseline error in {args.baseline}: {e}", 2)
    say(format_comparison(compare(report, baseline)))
    return 0


def _annotation_command(
    args: argparse.Namespace,
    env: Mapping[str, str] | None,
    factory: AnnotationsFactory,
    say: Callable[[str], None],
    fail: Callable[[str, int], int],
    err: TextIO,
) -> int:
    """`queue` and `import` (§10): the report, the labels file, and Langfuse through `factory`."""
    full_env = load_env(env)
    missing = [k for k in _LANGFUSE_ENV if not full_env.get(k)]
    if missing:
        return fail(
            f"{args.command} needs {', '.join(missing)}: set it in the environment or in .env.", 2
        )
    try:
        report = parse_report(args.report.read_text(encoding="utf-8"))
        stamp = report_stamp(report)
    except OSError as e:
        return fail(f"Cannot read {e.filename or args.report}: {e.strerror or e}", 2)
    except (UnicodeDecodeError, ReportError, ValueError) as e:
        return fail(f"Input error: {e}", 2)
    name = args.queue or default_queue_name(stamp)

    if args.command == "queue":
        selected = select_cases(
            report,
            feature=args.feature,
            scenario=args.scenario,
            persona=args.persona,
            status=args.status,
        )
        if not selected:
            return fail("No case in the report matches the filters; nothing queued.", 2)
        added = 0
        try:
            annotations = factory(full_env)
            config_id = annotations.ensure_score_config()
            queue_id = annotations.ensure_queue(name, config_id)
            by_case, duplicates = case_traces(annotations.run_traces(stamp))
            plan = plan_additions(selected, by_case, annotations.queued_trace_ids(queue_id))
            for _case_id, trace_id in plan.to_add:
                annotations.add_trace(queue_id, trace_id)
                added += 1
        except AnnotationError as e:
            if added:
                print(f"queue {name}: {added} added before the error", file=err)
            return fail(str(e), 2)
        if duplicates:
            say(f"{duplicates} duplicate trace(s) for a case tag; the latest start was used")
        say(
            f"queue {name}: {added} added, {plan.already_queued} already queued, "
            f"{plan.no_trace} no trace"
        )
        return 0

    # import
    labels_file = args.labels or labels_path_for(args.report)
    try:
        existing_text = labels_file.read_text(encoding="utf-8") if labels_file.exists() else ""
        current = parse_labels(existing_text)
    except OSError as e:
        return fail(f"Cannot read {labels_file}: {e.strerror or e}", 2)
    except (UnicodeDecodeError, LabelFileError) as e:
        return fail(f"Labels file error: {e}", 2)
    try:
        annotations = factory(full_env)
        found_id = annotations.find_queue(name)
        if found_id is None:
            return fail(f"Queue '{name}' does not exist; run `advisor-analysis queue` first.", 2)
        by_case, duplicates = case_traces(annotations.run_traces(stamp))
        scores = annotations.annotation_scores(found_id)
    except AnnotationError as e:
        return fail(str(e), 2)
    result = labels_from_scores(report, scores, by_case, current)
    if result.lines:
        prefix = "\n" if existing_text and not existing_text.endswith("\n") else ""
        try:
            labels_file.parent.mkdir(parents=True, exist_ok=True)
            with labels_file.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(prefix + "".join(result.lines))
        except OSError as e:
            return fail(f"Could not write {labels_file}: {e.strerror or e}", 1)
    if duplicates:
        say(f"{duplicates} duplicate trace(s) for a case tag; the latest start was used")
    if result.fail_without_critique:
        say(
            "fail without a critique, not written: "
            + ", ".join(result.fail_without_critique)
            + " (add a comment to the score in Langfuse, then import again)"
        )
    say(
        f"import: {len(result.lines)} labels written, {result.unchanged} unchanged, "
        f"{len(result.fail_without_critique)} fail without critique, "
        f"{result.outside_run} outside the run"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
