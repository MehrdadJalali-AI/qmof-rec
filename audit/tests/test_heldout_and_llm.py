"""Tests for the held-out set, the LLM pipeline (with the fake provider) and the report."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from rdflib import Graph

ROOT = Path(__file__).resolve().parents[2]
for sub in ("verifier", "graph", "pilot", "llm"):
    sys.path.insert(0, str(ROOT / "audit" / sub))

from claims import ClaimFrame  # noqa: E402
from evidence import strip_tracing  # noqa: E402
from extract_llm import extract_llm, validate  # noqa: E402
from providers import CachedLLM, FakeProvider  # noqa: E402
from verify import CONTRADICTED, SUPPORTED, Verifier  # noqa: E402

HELDOUT = ROOT / "audit" / "heldout"
RESULTS = ROOT / "audit" / "results"


@pytest.fixture(scope="module")
def heldout():
    cases = [json.loads(line) for line in (HELDOUT / "heldout_cases.jsonl").open()]
    frames = {}
    for line in (HELDOUT / "heldout_frames.jsonl").open():
        d = json.loads(line)
        cid = d.pop("case_id")
        frames[cid] = ClaimFrame(**d)
    return cases, frames, Graph().parse(RESULTS / "heldout_evidence_graph.ttl")


def test_heldout_has_no_pilot_material(heldout):
    cases, _, _ = heldout
    pilot = {q for line in (ROOT / "audit/pilot/pilot_cases.jsonl").open() for q in json.loads(line)["qmof_ids"]}
    assert not {q for c in cases for q in c["qmof_ids"]} & pilot


def test_oracle_frames_reproduce_constructed_labels(heldout):
    cases, frames, g = heldout
    v = Verifier(g)
    assert [c["case_id"] for c in cases if v.verify(frames[c["case_id"]]).verdict != c["expected_verdict"]] == []


def test_ablation_replicates_on_heldout(heldout):
    cases, frames, g = heldout
    v = Verifier(strip_tracing(g))
    correct = sum(v.verify(frames[c["case_id"]]).verdict == c["expected_verdict"] for c in cases)
    assert correct == 29


def test_cache_replays_without_provider(tmp_path):
    llm = CachedLLM(FakeProvider(), tmp_path / "c.jsonl")
    msgs = [{"role": "user", "content": "Recommended material: qmof-13a76dd\nband_gap: 3.309 eV"}]
    first = llm.complete(msgs)
    again = CachedLLM(FakeProvider(), tmp_path / "c.jsonl")
    assert again.complete(msgs) == first and again.hits == 1 and again.calls == 0


def test_llm_extraction_and_verification_with_fake(tmp_path):
    g = Graph().parse(RESULTS / "pilot_evidence_graph.ttl")
    llm = CachedLLM(FakeProvider(), tmp_path / "c.jsonl")
    frames = extract_llm(llm, "The density of qmof-13a76dd is 0.983 g/cm3. qmof-13a76dd has a lower density "
                              "than qmof-ac6a77a.", "q1_co2_adsorption|seed42|LEA", "qmof-13a76dd")
    verdicts = [Verifier(g).verify(f).verdict for f in frames]
    assert verdicts == [SUPPORTED, CONTRADICTED]


def test_validate_rejects_bad_frames():
    assert validate({"kind": "made_up", "materials": ["qmof-13a76dd"]}, "t", None, None).kind == "unparsed"
    assert validate({"kind": "value", "materials": ["qmof-13a76dd"], "prop": "colour",
                     "args": {"value": 1}}, "t", None, None).kind == "unparsed"
    assert validate({"kind": "compare", "materials": ["qmof-13a76dd"], "prop": "density",
                     "args": {"op": "gt"}}, "t", None, None).kind == "unparsed"
    ok = validate({"kind": "value", "materials": ["qmof-13a76dd"], "prop": "density",
                   "args": {"value": "0.98", "unit": "g/cm3"}}, "t", None, None)
    assert ok.kind == "value" and ok.args["value"] == 0.98
    # models write null for arguments that do not apply
    pair = {"kind": "compare", "materials": ["qmof-13a76dd", "qmof-ac6a77a"], "prop": "density"}
    assert validate({**pair, "args": {"op": "gt", "delta": None}}, "t", None, None).args == {"op": "gt", "delta": 0.0}
    assert validate({**pair, "args": {"op": None}}, "t", None, None).kind == "unparsed"
    assert validate({"kind": "value", "materials": ["qmof-13a76dd"], "prop": "density",
                     "args": {"value": None}}, "t", None, None).kind == "unparsed"


def test_stated_scores_are_checked_against_scores():
    qid, text = "qmof-13a76dd", "It has high scores for stability (1.0) and density (1.0). Its density is 0.98 g/cm3."
    frame = {"kind": "value", "materials": [qid], "prop": "density", "args": {"value": 1.0}, "text": "and density (1.0)"}
    assert validate(frame, text, None, None).kind == "score_value"
    assert validate({**frame, "args": {"value": 1.0, "unit": "score"}}, text, None, None).kind == "score_value"
    assert validate({**frame, "prop": "stability", "text": "stability (1.0)"}, text, None, None).kind == "score_value"
    assert validate({**frame, "args": {"value": 0.98, "unit": "g/cm3"}, "text": "density is 0.98 g/cm3"},
                    text, None, None).kind == "value"
