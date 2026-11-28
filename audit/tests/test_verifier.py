"""Tests for claim extraction, the verifier and the no-tracing ablation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from rdflib import Graph

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "audit" / "verifier"))
sys.path.insert(0, str(ROOT / "audit" / "graph"))
sys.path.insert(0, str(ROOT / "audit" / "pilot"))

from build_graph import QA, graph_snapshot_hash, validate  # noqa: E402
from claims import extract, template_frames  # noqa: E402
from evidence import strip_tracing  # noqa: E402
from verify import CONTRADICTED, INSUFFICIENT, SUPPORTED, Verifier, add_result  # noqa: E402

EVIDENCE = ROOT / "audit" / "results" / "pilot_evidence_graph.ttl"
PILOT = ROOT / "audit" / "pilot" / "pilot_cases.jsonl"


@pytest.fixture(scope="module")
def graph():
    return Graph().parse(EVIDENCE)


@pytest.fixture(scope="module")
def cases():
    return [json.loads(line) for line in PILOT.open(encoding="utf-8")]


def test_every_pilot_claim_is_parsed(cases):
    assert [c["case_id"] for c in cases if extract(c["claim"], c["context"]).kind == "unparsed"] == []


def test_traced_verifier_matches_reference_on_dev_set(graph, cases):
    v = Verifier(graph)
    wrong = [c["case_id"] for c in cases
             if v.verify(extract(c["claim"], c["context"])).verdict != c["labeller_1_verdict"]]
    assert wrong == []


def test_supported_and_contradicted_verdicts_cite_evidence(graph, cases):
    v = Verifier(graph)
    for c in cases:
        res = v.verify(extract(c["claim"], c["context"]))
        if res.verdict != INSUFFICIENT:
            assert res.inspected, c["case_id"]


def test_results_validate_against_shapes(graph, cases):
    v, out = Verifier(graph), Graph()
    snap = graph_snapshot_hash(graph)
    for c in cases[:10]:
        frame = extract(c["claim"], c["context"])
        add_result(out, f"t/{c['case_id']}", frame, v.verify(frame), snap)
    ok, report = validate(graph + out)
    assert ok, report


def test_missing_band_gap_is_never_a_calculated_zero(graph):
    res = Verifier(graph).verify(extract("qmof-01be70a has a calculated band gap of 0 eV."))
    assert res.verdict == INSUFFICIENT


def test_unit_conversion(graph):
    v = Verifier(graph)
    assert v.verify(extract("The density of qmof-13a76dd is about 983 kg/m3.")).verdict == SUPPORTED
    assert v.verify(extract("The density of qmof-13a76dd is 0.983 kg/m3.")).verdict == CONTRADICTED


def test_ablation_drops_tracing_but_keeps_outputs(graph):
    ab = strip_tracing(graph)
    for p in (QA.evidenceType, QA.missingInput, QA.fallbackPolicy, QA.usedInRanking, QA.sourceField):
        assert (None, p, None) not in ab
    assert (None, QA.availability, QA.Missing) in ab   # the availability mask is an existing output
    assert (None, QA.scoreValue, None) in ab
    assert not list(ab.subjects(None, QA.Transformation))


def test_ablation_loses_fallback_evidence(graph):
    frame = extract("The band-gap score of qmof-08a8daa contributed to its ranking score.",
                    "q3_lightweight_storage|seed48|Random|rank4")
    assert Verifier(graph).verify(frame).verdict == CONTRADICTED
    assert Verifier(strip_tracing(graph)).verify(frame).verdict == SUPPORTED  # wrongly supported


def test_application_claims_are_insufficient(graph):
    assert Verifier(graph).verify(extract("qmof-4050181 is stable in water.")).verdict == INSUFFICIENT


def test_template_frames():
    frames = template_frames(["Suitable electronic band gap", "Low density structure",
                              "Void fraction unavailable; porosity is not used for numerical ranking",
                              "Something new"], "qmof-13a76dd", "q1_co2_adsorption|seed42|LEA")
    assert [f.kind for f in frames] == ["score_backed", "score_backed", "missing_not_ranked", "unparsed"]


def test_template_claims_supported_on_real_run(graph):
    v = Verifier(graph)
    for f in template_frames(["Suitable electronic band gap", "Low density structure",
                              "Void fraction unavailable; porosity is not used for numerical ranking"],
                             "qmof-13a76dd", "q1_co2_adsorption|seed42|LEA"):
        assert v.verify(f).verdict == SUPPORTED, f.text
