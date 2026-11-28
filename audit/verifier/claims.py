"""Claim extraction: explanation text -> structured claim frames.

Rule-based baseline. Each pattern turns one kind of sentence into a
``ClaimFrame`` the verifier can check against the graph. Two inputs are
supported:

* free-text claims (e.g. the pilot set, or sentences split from an LLM
  explanation) via ``extract``;
* the fixed explanation strings QMOF-Rec's ``ExplainabilityEngine`` emits,
  via ``template_frames``.

A sentence no pattern matches becomes a frame of kind ``unparsed``; the
verifier answers it with insufficient evidence and the evaluation counts it
as an extraction miss, so coverage is visible rather than hidden.

The patterns were written against the pilot set, so agreement on the pilot
set is development-set agreement. An LLM extractor (Gemini, pinned model,
temperature 0) is the planned replacement for free text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

Q = r"(qmof-[0-9a-f]{7})"
NUM = r"(\d+(?:\.\d+)?)"

PROPS = [
    (r"band[- ]gap", "band_gap"),
    (r"void fraction|porosity", "void_fraction"),
    (r"stability(?: score)?", "stability"),
    (r"(?:semantic )?relevance(?: score)?", "semantic_relevance"),
    (r"proxy s", "proxy_s"),
    (r"proxy a", "proxy_a"),
    (r"density", "density"),
]
PROP_RE = "|".join(p for p, _ in PROPS)
QUERIES = [
    (r"co2", "q1_co2_adsorption"),
    (r"photocataly", "q2_photocatalysis"),
    (r"lightweight[- ]storage", "q3_lightweight_storage"),
    (r"balanced", "q4_balanced_discovery"),
    (r"insulating", "q5_insulating_frameworks"),
]
METHODS = ["ParetoCrowding", "LEA", "TOPSIS", "MMR", "Random", "Hybrid"]
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
WORDNUM = {"three": 3, "five": 5, "ten": 10}
UNITS = {"ev": "eV", "g/cm3": "g/cm3", "g/cm³": "g/cm3", "kg/m3": "kg/m3", "kg/m³": "kg/m3"}


@dataclass
class ClaimFrame:
    kind: str
    materials: list[str]
    prop: str | None = None
    args: dict[str, Any] = field(default_factory=dict)
    run: str | None = None
    text: str = ""
    claim_type: str = "property"


def prop_of(phrase: str) -> str | None:
    phrase = phrase.lower().strip()
    for pat, name in PROPS:
        if re.fullmatch(pat, phrase):
            return name
    return None


def run_from_text(text: str) -> str | None:
    t = text.lower()
    query = next((q for pat, q in QUERIES if re.search(pat, t)), None)
    method = next((m for m in METHODS if re.search(rf"\b{m.lower()}\b", t)), None)
    seed = re.search(r"seed\s*(\d+)", t)
    if query and method and seed:
        return f"{query}|seed{seed.group(1)}|{method}"
    return None


def run_from_context(context: str | None) -> str | None:
    if not context or context.count("|") < 2:
        return None
    return "|".join(context.split("|")[:3])


def _unit(u: str | None) -> str | None:
    return UNITS.get(u.lower()) if u else None


# (regex, builder) pairs, most specific first. Builders get the match and return a frame.
PATTERNS: list[tuple[str, Any]] = []


def pattern(regex: str):
    def deco(fn):
        PATTERNS.append((regex, fn))
        return fn
    return deco


@pattern(rf"set the ({PROP_RE})[- ]score of {Q} to {NUM} because its ({PROP_RE}) was (?:unavailable|missing)")
def _score_fallback(m):
    return ClaimFrame("score_fallback", [m[2]], prop_of(m[1]), {"value": float(m[3])}, claim_type="computation")


@pattern(rf"(proxy [sa]) for {Q} (?:was computed with its|replaced its) missing ({PROP_RE}) "
         rf"(?:replaced by|with the default) {NUM}")
def _proxy_replaced(m):
    return ClaimFrame("proxy_input_replaced", [m[2]], prop_of(m[3]),
                      {"proxy": prop_of(m[1]), "value": float(m[4])}, claim_type="computation")


@pattern(rf"ranking of {Q} used an observed ({PROP_RE})")
def _used_observed(m):
    return ClaimFrame("used_observed", [m[1]], prop_of(m[2]), claim_type="computation")


@pattern(rf"the ({PROP_RE})[- ]score of {Q} contributed to its ranking")
def _contributes(m):
    return ClaimFrame("used_in_ranking", [m[2]], prop_of(m[1]), claim_type="computation")


@pattern(rf"the ({PROP_RE}) of {Q}(?: \({NUM} ?([\w/³]+)\))? lies within the {NUM}-{NUM} ?ev window")
def _window(m):
    return ClaimFrame("in_window", [m[2]], prop_of(m[1]),
                      {"value": float(m[3]) if m[3] else None, "unit": _unit(m[4]),
                       "lo": float(m[5]), "hi": float(m[6])}, claim_type="computation")


@pattern(rf"the ({PROP_RE}) of {Q}(?: \({NUM} ?([\w/³]+)\))? was used (?:in the .*ranking|to rank it)")
def _used(m):
    return ClaimFrame("used_in_ranking", [m[2]], prop_of(m[1]),
                      {"value": float(m[3]) if m[3] else None, "unit": _unit(m[4])}, claim_type="computation")


@pattern(rf"metadata density of {Q} agrees with the density computed from its relaxed cif \(within {NUM} ?%\)")
def _cif_agree(m):
    return ClaimFrame("cif_agreement", [m[1]], "density", {"tol": float(m[2]) / 100, "agree": True})


@pattern(rf"density recorded for {Q} conflicts with the density of its own relaxed cif")
def _cif_conflict(m):
    return ClaimFrame("cif_agreement", [m[1]], "density", {"tol": 0.01, "agree": False})


@pattern(rf"conflicting ({PROP_RE}) records for (\S+?):? {Q} lists .* and {Q} lists")
def _formula_conflict(m):
    return ClaimFrame("record_conflict", [m[3], m[4]], prop_of(m[1]), {"formula": m[2]})


@pattern(rf"{Q} and {Q} are the same material")
def _same(m):
    return ClaimFrame("same_material", [m[1], m[2]])


@pattern(rf"the (hse06|pbe) band gap of {Q} conflicts with its (hse06|pbe) band gap")
def _functional_conflict(m):
    return ClaimFrame("functional_conflict", [m[2]], "band_gap", {"f1": m[1].upper(), "f2": m[3].upper()})


@pattern(rf"record conflict for {Q}: its ({PROP_RE}) differs between .*runs")
def _cross_run(m):
    return ClaimFrame("cross_run_conflict", [m[1]], prop_of(m[2]), claim_type="computation")


@pattern(rf"{Q} was ranked (first|second|third|fourth|fifth|\d+)\w* by (\w+) for the (.+?) query \(seed (\d+)\)")
def _rank(m):
    rank = ORDINALS.get(m[2]) or int(m[2])
    return ClaimFrame("rank", [m[1]], None, {"rank": rank}, run=run_from_text(m[0]), claim_type="computation")


@pattern(rf"{Q} has the (lowest|highest|widest|narrowest) ({PROP_RE}) of the (\w+) (\w+) picks for the (.+?) "
         rf"query \(seed (\d+)\)")
def _extreme(m):
    k = WORDNUM.get(m[4]) or int(m[4])
    return ClaimFrame("extreme_in_run", [m[1]], prop_of(m[3]),
                      {"extreme": "min" if m[2] in ("lowest", "narrowest") else "max", "k": k},
                      run=run_from_text(m[0]))


@pattern(rf"{Q} has an? ({PROP_RE}) more than {NUM} ?ev (wider|narrower|higher|lower) than (?:that of )?{Q}")
def _compare_delta(m):
    op = "gt" if m[4] in ("wider", "higher") else "lt"
    return ClaimFrame("compare", [m[1], m[5]], prop_of(m[2]), {"op": op, "delta": float(m[3])})


@pattern(rf"{Q} has an? (lower|higher|wider|narrower|larger|smaller) ({PROP_RE}) than (?:that of )?{Q}")
def _compare(m):
    op = "gt" if m[2] in ("higher", "wider", "larger") else "lt"
    return ClaimFrame("compare", [m[1], m[4]], prop_of(m[3]), {"op": op, "delta": 0.0})


# -- evidence type and method claims ------------------------------------------

@pattern(rf"the ({PROP_RE}) of {Q}(?: \({NUM} ?([\w/³]+)\))? is a computed value")
def _ev_computed(m):
    return ClaimFrame("evidence_type", [m[2]], prop_of(m[1]),
                      {"type": "Computed", "value": float(m[3]) if m[3] else None, "unit": _unit(m[4])})


@pattern(rf"the ({PROP_RE}) of {Q}(?: \({NUM} ?([\w/³]+)\))? (?:was|is) measured experimentally")
def _ev_experimental(m):
    return ClaimFrame("evidence_type", [m[2]], prop_of(m[1]),
                      {"type": "Experimental", "value": float(m[3]) if m[3] else None, "unit": _unit(m[4])})


@pattern(rf"the ({PROP_RE}) of {Q} is based on measured")
def _ev_measured(m):
    return ClaimFrame("evidence_type", [m[2]], prop_of(m[1]), {"type": "Experimental", "target": "score"})


@pattern(rf"the ({PROP_RE}) of {Q} was computed with the (hse06|pbe) functional")
def _ev_functional(m):
    return ClaimFrame("evidence_type", [m[2]], prop_of(m[1]), {"type": "Computed", "functional": m[3].upper()})


@pattern(rf"the ({PROP_RE}) of {Q} is a heuristic derived from its ({PROP_RE})")
def _ev_heuristic(m):
    return ClaimFrame("evidence_type", [m[2]], prop_of(m[1]),
                      {"type": "HeuristicProxy", "target": "score", "input": prop_of(m[3])},
                      claim_type="computation")


@pattern(rf"(proxy [sa]|the (?:semantic )?relevance score) (?:for|of) {Q}.*? is an? (?:trained |learned )?"
         rf"(graphsage|gnn|neural|embedding|machine[- ]learning)")
def _ev_learned(m):
    return ClaimFrame("evidence_type", [m[2]], prop_of(m[1].replace("the ", "")),
                      {"type": "Predicted", "target": "score", "model": m[3]}, claim_type="computation")


@pattern(rf"an? (?:machine[- ]learning|ml|gnn) model predicts an? ({PROP_RE}) of {NUM} ?(\w+) for {Q}")
def _prediction(m):
    return ClaimFrame("prediction_exists", [m[4]], prop_of(m[1]), {"value": float(m[2]), "unit": _unit(m[3])})


# -- plain value claims ---------------------------------------------------------

@pattern(rf"{Q} has an? (?:(calculated|computed|measured|experimental) )?({PROP_RE}) of {NUM} ?([\w/³]+)")
def _value_has(m):
    return ClaimFrame("value", [m[1]], prop_of(m[3]),
                      {"value": float(m[4]), "unit": _unit(m[5]), "qualifier": m[2], "approx": False,
                       "decimals": len(m[4].split(".")[1]) if "." in m[4] else 0})


@pattern(rf"the ({PROP_RE}) of {Q} is (about |approximately |around |~)?{NUM} ?([\w/³]+)")
def _value_is(m):
    return ClaimFrame("value", [m[2]], prop_of(m[1]),
                      {"value": float(m[4]), "unit": _unit(m[5]), "qualifier": None, "approx": bool(m[3]),
                       "decimals": len(m[4].split(".")[1]) if "." in m[4] else 0})


# -- application claims: the graph has no property that could support them ----

APPLICATIONS = [
    (r"experimentally validated|experimentally tested|synthesi[sz]ed", "experimental_validation"),
    (r"co2 uptake|good co2 adsorbent|co2 capture", "co2_adsorption_performance"),
    (r"photocatalyst|photocatalytic", "photocatalytic_activity"),
    (r"highly porous|porous|high porosity", "porosity"),
    (r"stable in water|water[- ]stable|hydrolytic", "water_stability"),
    (r"thermally stable|thermal stability", "thermal_stability"),
    (r"conductiv", "conductivity"),
]
APPLICATION_EVIDENCE = {"porosity": "void_fraction"}  # graph property that would bear on it


def _application(text: str, mats: list[str]) -> ClaimFrame | None:
    t = text.lower()
    for pat, aspect in APPLICATIONS:
        if re.search(pat, t):
            because = re.search(rf"because its ({PROP_RE}) is", t)
            return ClaimFrame("application", mats, APPLICATION_EVIDENCE.get(aspect),
                              {"aspect": aspect, "because": prop_of(because.group(1)) if because else None},
                              claim_type="application")
    return None


def extract(text: str, context: str | None = None) -> ClaimFrame:
    t = " ".join(text.strip().rstrip(".").split())
    low = t.lower()
    mats = re.findall(Q, low)
    for regex, build in PATTERNS:
        m = re.search(regex, low)
        if m:
            frame = build(m)
            break
    else:
        frame = _application(low, mats) or ClaimFrame("unparsed", mats)
    frame.text = text
    if frame.run is None:
        frame.run = run_from_text(low) if frame.kind == "used_in_ranking" else None
        frame.run = frame.run or run_from_context(context)
    return frame


# -- QMOF-Rec ExplainabilityEngine templates ------------------------------------

TEMPLATES = {
    # emitted when band_gap_score > 0.8: the run's band-gap rule gave a top score
    "Suitable electronic band gap": lambda q, run: ClaimFrame(
        "score_backed", [q], "band_gap", {"min_score": 0.8}, run=run),
    # emitted when density_score > 0.8: density in the top bin (< 1.0 g/cm3)
    "Low density structure": lambda q, run: ClaimFrame(
        "score_backed", [q], "density", {"min_score": 0.8}, run=run),
    "Void fraction unavailable; porosity is not used for numerical ranking": lambda q, run: ClaimFrame(
        "missing_not_ranked", [q], "void_fraction", run=run, claim_type="computation"),
}


def template_frames(explanations: list[str], qmof_id: str, run: str | None) -> list[ClaimFrame]:
    frames = []
    for text in explanations:
        build = TEMPLATES.get(text)
        frame = build(qmof_id, run) if build else ClaimFrame("unparsed", [qmof_id], run=run)
        frame.text = text
        frames.append(frame)
    return frames
