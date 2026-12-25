"""Annotation analysis: uses made-up labels in temporary files only, never real annotations."""
import csv
import json
import sys
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")
AUDIT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(AUDIT / "annotation"), str(AUDIT / "results")]
import analyse  # noqa: E402
import clustered_tests as ct  # noqa: E402


def book(path, labels):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Claims"
    ws.append(["claim_id", "claim", "verdict"])
    for k, v in labels.items():
        ws.append([k, "x", v])
    wb.save(path)
    return path


def test_blank_labels_are_refused(tmp_path):
    a = book(tmp_path / "a.xlsx", {"C1": "supported", "C2": None})
    b = book(tmp_path / "b.xlsx", {"C1": "supported", "C2": "supported"})
    with pytest.raises(SystemExit, match="1 of 2 items"):
        analyse.main(["agreement", str(a), str(b)])


def test_table3_needs_adjudication(tmp_path):
    a = book(tmp_path / "a.xlsx", {"C1": "supported", "C2": "contradicted"})
    b = book(tmp_path / "b.xlsx", {"C1": "supported", "C2": "supported"})
    key, adj = tmp_path / "k.csv", tmp_path / "adj.csv"
    key.write_text("claim_id,set,case_id,draft_label\nC1,pilot,P1,supported\nC2,pilot,P2,supported\n")
    analyse.main(["agreement", str(a), str(b), "--key", str(key), "--write-adjudication", str(adj)])
    assert [r["item_id"] for r in csv.DictReader(adj.open())] == ["C2"]
    with pytest.raises(SystemExit, match="C2"):
        analyse.main(["table3", str(a), str(b), "--key", str(key), "--adjudication", str(adj)])


def test_table3_reproduces_stored_metrics():
    final = {}
    for tag, path in (("pilot", "pilot/pilot_cases.jsonl"), ("heldout", "heldout/heldout_cases.jsonl")):
        for line in (AUDIT / path).open():
            c = json.loads(line)
            final[tag, c["case_id"]] = c.get("labeller_1_verdict") or c["expected_verdict"]
    d = json.loads((AUDIT / "results/heldout_oracle_eval.json").read_text())
    for cond in ("with_tracing", "without_tracing"):
        s = analyse.scores([final["heldout", c["case_id"]] for c in d[cond]["cases"]], [c["verdict"] for c in d[cond]["cases"]])
        assert s["kappa"] == pytest.approx(d[cond]["metrics"]["kappa"])
        assert s["macro_f1"] == pytest.approx(d[cond]["metrics"]["macro_f1"])


def test_sign_flip():
    assert ct.sign_flip([1] * 12) == pytest.approx(2 / 2**12)
    assert ct.sign_flip([1, -1, 0]) == 1.0
