"""§39 AC6: the pair viewer over a test client, and the `view-pairs` command."""

import io
import json
import re
from datetime import UTC, datetime

import pytest
from starlette.testclient import TestClient

from advisor.evals import pairwise as pw
from advisor.evals.analysis import main
from advisor.evals.view import make_pairs_app
from tests.paired_world import World

NOW = datetime(2026, 12, 13, 9, 0, 0, tzinfo=UTC)
STEM_A, STEM_B = "STEMAAA-ollama", "STEMBBB-ollama"
IDS = [f"c{i}" for i in range(8)]


@pytest.fixture
def w(tmp_path):
    world = World(tmp_path)
    statuses = {i: "PASS" for i in IDS} | {"err": "ERROR"}
    world.add_report(STEM_A, statuses, answers={i: f"ANSWER-A-{i}" for i in statuses})
    world.add_report(
        STEM_B, statuses | {"err": "PASS"}, answers={i: f"ANSWER-B-{i}" for i in statuses}
    )
    return world


def labels_path(w):
    return w.pairwise / "labels" / f"{STEM_A}__{STEM_B}.jsonl"


def client(w):
    app = make_pairs_app(
        w.runs / f"{STEM_A}.json", w.runs / f"{STEM_B}.json", labels_path(w), lambda: NOW
    )
    return TestClient(app, follow_redirects=False)


def lines(w):
    p = labels_path(w)
    return [json.loads(x) for x in p.read_text("utf-8").splitlines()] if p.exists() else []


def shown(html):
    one = html.split("Answer 1")[1].split("Answer 2")[0]
    return "a" if "ANSWER-A-" in one else "b"


def test_the_page_never_names_the_reports(w):
    c = client(w)
    for case_id in IDS:
        html = c.get(f"/c/{case_id}").text
        for word in ("STEMAAA", "STEMBBB", "ollama", ".json", "PASS", "FAIL", "status"):
            assert word not in html
        assert "Answer 1" in html and "Answer 2" in html
        assert f"question {case_id}" in html


def test_the_display_order_is_stable_across_requests_and_follows_the_hash(w):
    c = client(w)
    first = {i: shown(c.get(f"/c/{i}").text) for i in IDS}
    again = {i: shown(client(w).get(f"/c/{i}").text) for i in IDS}
    assert first == again
    assert first == {i: "a" if pw.display_order(i, STEM_A, STEM_B) else "b" for i in IDS}
    assert set(first.values()) == {"a", "b"}  # both orders occur


def test_an_error_case_is_not_shown(w):
    assert client(w).get("/c/err").status_code == 404


def test_index_redirects_to_the_first_case(w):
    r = client(w).get("/")
    assert r.status_code == 303 and r.headers["location"] == "/c/c0"


@pytest.mark.parametrize("case_id", IDS[:4])
def test_a_save_appends_one_line_and_maps_the_choice_back(w, case_id):
    c = client(w)
    html = c.get(f"/c/{case_id}").text
    first = shown(html)  # the side shown as "1"
    r = c.post(f"/c/{case_id}/choice", data={"choice": "1", "note": " nice "})
    assert r.status_code == 303
    (row,) = lines(w)
    assert row["case_id"] == case_id
    assert row["choice"] == first  # "1" maps back to whoever was shown first
    assert row["note"] == "nice"
    assert row["labelled_at"] == "2026-12-13T09:00:00Z"
    assert row["question"] == f"question {case_id}"
    assert row["answer_a"] == f"ANSWER-A-{case_id}" and row["answer_b"] == f"ANSWER-B-{case_id}"
    c.post(f"/c/{case_id}/choice", data={"choice": "2"})
    assert lines(w)[1]["choice"] == ("b" if first == "a" else "a")
    c.post(f"/c/{case_id}/choice", data={"choice": "tie"})
    assert [x["choice"] for x in lines(w)][2] == "tie"
    assert pw.parse_pair_labels(labels_path(w).read_text("utf-8"))[case_id].choice == "tie"


def test_both_display_orders_are_mapped_back_correctly(w):
    c = client(w)
    seen = set()
    for i in IDS:
        before = len(lines(w))
        order = shown(c.get(f"/c/{i}").text)
        c.post(f"/c/{i}/choice", data={"choice": "1"})
        assert len(lines(w)) == before + 1
        assert lines(w)[-1]["choice"] == order
        seen.add(order)
    assert seen == {"a", "b"}


def test_a_bad_choice_is_refused_and_writes_nothing(w):
    c = client(w)
    for bad in ("3", "a", "", "0"):
        r = c.post("/c/c0/choice", data={"choice": bad})
        assert r.status_code == 422
        assert "Choose 1, 2 or tie" in r.text
    assert lines(w) == []
    assert c.post("/c/nope/choice", data={"choice": "1"}).status_code == 404


def test_the_current_choice_is_shown_in_the_order_of_the_page(w):
    c = client(w)
    c.post("/c/c0/choice", data={"choice": "2"})
    html = c.get("/c/c0").text
    assert re.search(r"Current choice: <span>2</span>", html)
    assert "chosen 1" in html
    # a new app reads the saved line back
    assert "Current choice: <span>2</span>" in client(w).get("/c/c0").text


def test_next_link_and_saving_the_last_case(w):
    c = client(w)
    assert 'id="next"' in c.get("/c/c0").text and 'id="prev"' not in c.get("/c/c0").text
    r = c.post("/c/c0/choice", data={"choice": "tie"})
    assert r.headers["location"] == "/c/c1"
    r = c.post("/c/c7/choice", data={"choice": "tie"})
    assert r.headers["location"] == "/c/c7?saved=1"
    assert "Saved" in c.get("/c/c7?saved=1").text


def test_the_command_serves_on_loopback_with_the_default_label_file(w, monkeypatch):
    monkeypatch.chdir(w.root)
    served = []
    out, err = io.StringIO(), io.StringIO()
    code = main(
        [
            "view-pairs",
            str(w.runs / f"{STEM_A}.json"),
            str(w.runs / f"{STEM_B}.json"),
            "--port",
            "5239",
        ],
        out=out,
        err=err,
        serve=lambda app, host, port: served.append((host, port)),
    )
    assert code == 0, err.getvalue()
    assert served == [("127.0.0.1", 5239)]
    assert "pairwise" in out.getvalue() and f"{STEM_A}__{STEM_B}.jsonl" in out.getvalue()


def test_the_command_exits_2_on_a_missing_or_bad_file(w):
    out, err = io.StringIO(), io.StringIO()
    code = main(
        ["view-pairs", "nope.json", str(w.runs / f"{STEM_B}.json")],
        out=out,
        err=err,
        serve=lambda *a: None,
    )
    assert code == 2 and "Cannot read" in err.getvalue()
    bad = labels_path(w)
    bad.parent.mkdir(parents=True)
    bad.write_text("{nope\n", encoding="utf-8")
    code = main(
        [
            "view-pairs",
            str(w.runs / f"{STEM_A}.json"),
            str(w.runs / f"{STEM_B}.json"),
            "--labels",
            str(bad),
        ],
        out=out,
        err=err,
        serve=lambda *a: None,
    )
    assert code == 2 and "line 1" in err.getvalue()
