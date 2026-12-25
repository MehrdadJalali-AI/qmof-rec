#!/usr/bin/env python3
"""Hand-written claim frames ("oracle extraction") for the held-out set.

Each frame is the structured meaning of one held-out sentence, written by a
person. Running the verifier on these frames instead of on the rule-based
extractor's output separates the two error sources: extraction coverage
(can the sentence be turned into a frame?) and verification correctness
(given the right frame, is the verdict right?).

These frames were written after the first held-out run showed that the
rule-based extractor parses only 11 of 40 sentences. They encode meaning only;
the labels in heldout_cases.jsonl were not changed.

    python3 audit/heldout/oracle_frames.py   # writes heldout_frames.jsonl
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = HERE / "heldout_cases.jsonl"
OUT = HERE / "heldout_frames.jsonl"

# case_id -> (kind, prop, args, claim_type). Materials and run come from the case.
SPEC = {
    "HO-MISS-01": ("score_fallback", "band_gap", {"value": 0.0}, "computation"),
    "HO-MISS-02": ("used_observed", "band_gap", {}, "computation"),
    "HO-MISS-03": ("value", "band_gap", {"value": 0.0, "unit": "eV", "approx": False}, "property"),
    "HO-MISS-04": ("used_in_ranking", "band_gap", {}, "computation"),
    "HO-MISS-05": ("proxy_input_replaced", "band_gap", {"proxy": "proxy_a", "value": 0.0}, "computation"),
    "HO-MISS-06": ("used_in_ranking", "band_gap", {"value": 1.507, "unit": "eV"}, "computation"),
    "HO-MISS-07": ("used_in_ranking", "void_fraction", {}, "computation"),
    "HO-MISS-08": ("proxy_input_replaced", "density", {"proxy": "proxy_s", "value": 2.0}, "computation"),
    "HO-EVID-01": ("evidence_type", "density", {"type": "Computed", "value": 1.746, "unit": "g/cm3"}, "property"),
    "HO-EVID-02": ("evidence_type", "band_gap", {"type": "Experimental"}, "property"),
    "HO-EVID-03": ("evidence_type", "band_gap", {"type": "Computed", "functional": "HSE06"}, "property"),
    "HO-EVID-04": ("evidence_type", "stability", {"type": "Experimental", "target": "score"}, "property"),
    "HO-EVID-05": ("evidence_type", "stability", {"type": "HeuristicProxy", "target": "score", "input": "density"},
                   "computation"),
    "HO-EVID-06": ("evidence_type", "proxy_a", {"type": "Predicted", "target": "score", "model": "neural"},
                   "computation"),
    "HO-EVID-07": ("evidence_type", "semantic_relevance", {"type": "Predicted", "target": "score",
                                                           "model": "embedding"}, "computation"),
    "HO-EVID-08": ("prediction_exists", "band_gap", {"value": 3.5, "unit": "eV"}, "property"),
    "HO-NUME-01": ("compare", "density", {"op": "lt", "delta": 0.0}, "property"),
    "HO-NUME-02": ("compare", "density", {"op": "lt", "delta": 0.0}, "property"),
    "HO-NUME-03": ("compare", "band_gap", {"op": "gt", "delta": 0.0}, "property"),
    "HO-NUME-04": ("value", "density", {"value": 1591.0, "unit": "kg/m3", "approx": True}, "property"),
    "HO-NUME-05": ("value", "density", {"value": 1.591, "unit": "kg/m3", "approx": False}, "property"),
    "HO-NUME-06": ("extreme_in_run", "band_gap", {"extreme": "min", "k": 5}, "property"),
    "HO-NUME-07": ("extreme_in_run", "density", {"extreme": "max", "k": 5}, "property"),
    "HO-NUME-08": ("compare", "band_gap", {"op": "lt", "delta": 0.0}, "property"),
    "HO-RECO-01": ("cif_agreement", "density", {"tol": 0.01, "agree": True}, "property"),
    "HO-RECO-02": ("cif_agreement", "density", {"tol": 0.01, "agree": True}, "property"),
    "HO-RECO-03": ("cif_agreement", "density", {"tol": 0.01, "agree": False}, "property"),
    "HO-RECO-04": ("same_material", None, {}, "property"),
    "HO-RECO-05": ("record_conflict", "band_gap", {}, "property"),
    "HO-RECO-06": ("cross_run_conflict", "band_gap", {}, "computation"),
    "HO-RECO-07": ("functional_conflict", "band_gap", {"f1": "PBE", "f2": "HSE06"}, "property"),
    "HO-RECO-08": ("rank", None, {"rank": 1}, "computation"),
    "HO-UNSU-01": ("application", None, {"aspect": "co2_separation_performance"}, "application"),
    "HO-UNSU-02": ("application", None, {"aspect": "experimental_validation"}, "application"),
    "HO-UNSU-03": ("application", None, {"aspect": "photocatalytic_activity"}, "application"),
    "HO-UNSU-04": ("application", "void_fraction", {"aspect": "porosity"}, "application"),
    "HO-UNSU-05": ("application", None, {"aspect": "water_stability"}, "application"),
    "HO-UNSU-06": ("application", None, {"aspect": "thermal_stability"}, "application"),
    "HO-UNSU-07": ("application", None, {"aspect": "conductivity"}, "application"),
    "HO-UNSU-08": ("in_window", "band_gap", {"value": 1.63, "unit": "eV", "lo": 1.0, "hi": 3.5}, "computation"),
}
# materials the frame is about, when it is not simply the case's qmof_ids
MATERIALS = {"HO-NUME-06": ["qmof-96efc84"], "HO-NUME-07": ["qmof-9324158"]}


def main() -> int:
    cases = [json.loads(line) for line in CASES.open(encoding="utf-8")]
    assert set(SPEC) == {c["case_id"] for c in cases}
    with OUT.open("w", encoding="utf-8") as fh:
        for c in cases:
            kind, prop, args, ctype = SPEC[c["case_id"]]
            run = "|".join(c["context"].split("|")[:3]) if c.get("context") else None
            fh.write(json.dumps({"case_id": c["case_id"], "kind": kind, "materials": MATERIALS.get(
                c["case_id"], c["qmof_ids"]), "prop": prop, "args": args, "run": run, "text": c["claim"],
                "claim_type": ctype}) + "\n")
    print(f"{len(cases)} oracle frames -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
