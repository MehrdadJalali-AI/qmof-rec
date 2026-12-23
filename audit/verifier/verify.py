"""Rule-based verifier: claim frames -> verdicts with cited evidence.

Every rule reads the provenance graph through SPARQL lookups and returns a
``Result``: a verdict (supported / contradicted / insufficient_evidence), a
reason, the graph nodes it inspected, and the rule that decided. Results can
be written back as ``qa:VerificationResult`` nodes that pass ``shapes.ttl``.

When the graph carries no dependency tracing (the ablation graph), the rules
fall back to what a verifier could assume from untraced outputs, and say so in
the reason: a present value is taken as observed, and a score that exists is
taken as used in ranking.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import unquote

from rdflib import RDF, RDFS, Graph, Literal, URIRef
from rdflib.namespace import XSD

from claims import ClaimFrame
from evidence import PROV, QA, UNIT, material_iri, observation_iri

VERIFIER_VERSION = "qmof-audit-verifier/0.1"
VERIFIER_AGENT = QA["agent/qmof-audit-verifier"]
SUPPORTED, CONTRADICTED, INSUFFICIENT = "supported", "contradicted", "insufficient_evidence"
VERDICT_IRI = {SUPPORTED: QA.Supported, CONTRADICTED: QA.Contradicted, INSUFFICIENT: QA.InsufficientEvidence}
CLAIM_TYPE_IRI = {"computation": QA.ComputationClaim, "property": QA.PropertyClaim,
                  "application": QA.ApplicationClaim}
SCORE_ONLY = {"stability", "semantic_relevance", "proxy_s", "proxy_a"}
UNIT_NAMES = {UNIT.EV: "eV", UNIT["GM-PER-CentiM3"]: "g/cm3", UNIT.UNITLESS: ""}
TO_BASE = {"kg/m3": ("g/cm3", 1e-3)}  # claim unit -> (graph unit, factor)
LEARNED = re.compile(r"graphsage|gnn|neural|embedding|trained|learned|machine", re.I)

PREFIXES = """PREFIX qa: <https://github.com/MehrdadJalali-AI/qmof-rec/audit#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX qudt: <http://qudt.org/schema/qudt/>
"""
OBS_Q = PREFIXES + """SELECT ?obs ?avail ?val ?unit ?ev ?field WHERE {
  ?obs a qa:PropertyObservation ; qa:ofMaterial ?m ; qa:propertyName ?p .
  OPTIONAL { ?obs qa:availability ?avail }
  OPTIONAL { ?obs qa:hasValue ?v . ?v qudt:numericValue ?val ; qudt:unit ?unit }
  OPTIONAL { ?obs qa:evidenceType ?ev }
  OPTIONAL { ?obs qa:sourceField ?field }
}"""
SCORE_Q = PREFIXES + """SELECT ?score ?val ?ev ?used ?tx ?rule ?fallback WHERE {
  ?score a qa:Score ; qa:ofMaterial ?m ; qa:propertyName ?p .
  OPTIONAL { ?score qa:scoreValue ?val }
  OPTIONAL { ?score qa:evidenceType ?ev }
  OPTIONAL { ?score qa:usedInRanking ?used }
  OPTIONAL { ?score prov:wasGeneratedBy ?tx . ?tx a qa:Transformation ; qa:rule ?rule .
             OPTIONAL { ?tx qa:fallbackPolicy ?fallback } }
}"""
TX_LINKS_Q = PREFIXES + """SELECT ?kind ?node WHERE {
  { ?tx qa:missingInput ?node . BIND("missing" AS ?kind) }
  UNION { ?tx prov:used ?node . BIND("used" AS ?kind) }
}"""
SEL_Q = PREFIXES + """SELECT ?sel ?rank ?m WHERE {
  ?sel a qa:Selection ; prov:wasGeneratedBy ?run ; qa:rank ?rank ; qa:ofMaterial ?m .
} ORDER BY ?rank"""


@dataclass
class Result:
    verdict: str
    reason: str
    rule: str
    inspected: list[URIRef] = field(default_factory=list)


@dataclass
class Obs:
    node: URIRef | None
    avail: str | None          # "Observed" / "Missing" / None (untraced)
    value: float | None
    unit: str | None
    evidence: str | None
    field: str | None

    @property
    def effective(self) -> str | None:
        if self.avail:
            return self.avail
        return "Observed" if self.value is not None else None

    @property
    def assumed(self) -> bool:
        return self.avail is None and self.value is not None


@dataclass
class ScoreInfo:
    node: URIRef
    run: str
    value: float | None
    evidence: str | None
    used: bool | None
    tx: URIRef | None
    rule: str | None
    fallback: str | None
    missing: list[URIRef] = field(default_factory=list)
    used_inputs: list[URIRef] = field(default_factory=list)


def _local(term) -> str | None:
    return str(term).split("#")[-1] if term is not None else None


def close(claimed: float, actual: float, approx: bool) -> bool:
    tol = 0.02 if approx else 0.005
    return abs(claimed - actual) <= max(tol * abs(actual), 1e-6)


class Verifier:
    def __init__(self, graph: Graph):
        self.g = graph
        self.traced = (None, QA.availability, None) in graph

    # -- lookups ------------------------------------------------------------------

    def obs(self, qid: str, prop: str) -> Obs:
        rows = list(self.g.query(OBS_Q, initBindings={"m": material_iri(qid), "p": Literal(prop)}))
        if not rows:
            return Obs(None, None, None, None, None, None)
        r = rows[0]
        return Obs(r.obs, _local(r.avail), float(r.val) if r.val is not None else None,
                   UNIT_NAMES.get(r.unit), _local(r.ev), str(r.field) if r.field else None)

    def scores(self, qid: str, prop: str, run: str | None = None) -> list[ScoreInfo]:
        out = []
        for r in self.g.query(SCORE_Q, initBindings={"m": material_iri(qid), "p": Literal(prop)}):
            score_run = unquote(str(r.score).split("score/", 1)[1]).rsplit("/", 2)[0]
            if run and score_run != run:
                continue
            info = ScoreInfo(r.score, score_run, float(r.val) if r.val is not None else None, _local(r.ev),
                             bool(r.used.toPython()) if r.used is not None else None, r.tx,
                             str(r.rule) if r.rule else None, str(r.fallback) if r.fallback else None)
            if r.tx is not None:
                for row in self.g.query(TX_LINKS_Q, initBindings={"tx": r.tx}):
                    (info.missing if str(row.kind) == "missing" else info.used_inputs).append(row.node)
            out.append(info)
        return sorted(out, key=lambda s: s.run)

    def selections(self, run: str) -> list[tuple[int, str, URIRef]]:
        from evidence import _iri
        rows = self.g.query(SEL_Q, initBindings={"run": _iri("run", run)})
        return [(int(r.rank), str(r.m).rsplit("/", 1)[1], r.sel) for r in rows]

    @staticmethod
    def _claimed_value(frame: ClaimFrame, obs: Obs) -> float | None:
        v, unit = frame.args.get("value"), frame.args.get("unit")
        if v is None:
            return None
        if unit in TO_BASE and TO_BASE[unit][0] == obs.unit:
            return v * TO_BASE[unit][1]
        return v

    @staticmethod
    def _untraced(obs: Obs) -> str:
        return " (no availability recorded; the value is assumed observed)" if obs.assumed else ""

    # -- dispatch -----------------------------------------------------------------

    def verify(self, frame: ClaimFrame) -> Result:
        handler = getattr(self, f"_v_{frame.kind}", None)
        if handler is None:
            return Result(INSUFFICIENT, "The claim could not be parsed into a checkable form.", "unparsed")
        return handler(frame)

    # -- rules: missing inputs and fallbacks ----------------------------------------

    def _v_score_fallback(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        scores = self.scores(qid, prop, f.run)
        if not scores:
            return Result(INSUFFICIENT, f"No {prop} score for {qid} in the graph.", "score_fallback")
        s = scores[0]
        nodes = [s.node, obs.node] + ([s.tx] if s.tx else [])
        if s.tx is None:
            return Result(INSUFFICIENT, f"The {prop} score is {s.value}, but no transformation records why.",
                          "score_fallback", nodes)
        if obs.effective == "Observed":
            return Result(CONTRADICTED, f"The {prop} of {qid} was available ({obs.value} {obs.unit}); "
                          "no fallback was applied.", "score_fallback", nodes)
        if obs.node in s.missing and s.fallback and str(f.args["value"]) in s.fallback:
            return Result(SUPPORTED, f"The {prop} is missing; the transformation declares it as a missing input "
                          f"with fallback '{s.fallback}', and the score is {s.value}.", "score_fallback", nodes)
        return Result(INSUFFICIENT, "The trace does not record this fallback.", "score_fallback", nodes)

    def _v_proxy_input_replaced(self, f):
        qid, prop, proxy, value = f.materials[0], f.prop, f.args["proxy"], f.args["value"]
        obs = self.obs(qid, prop)
        if obs.effective == "Observed":
            return Result(CONTRADICTED, f"The {prop} of {qid} is available ({obs.value} {obs.unit})"
                          f"{self._untraced(obs)}, so {proxy} had nothing to replace.", "proxy_input_replaced",
                          [obs.node])
        scores = [s for s in self.scores(qid, proxy) if s.tx is not None]
        scores.sort(key=lambda s: s.run != f.run)
        for s in scores:
            if obs.node in s.missing and s.fallback:
                nodes = [obs.node, s.tx, s.node]
                if f"{prop}: replaced by {value}" in s.fallback:
                    return Result(SUPPORTED, f"{proxy} declares {prop} as a missing input with fallback "
                                  f"'{s.fallback}'.", "proxy_input_replaced", nodes)
                return Result(CONTRADICTED, f"{proxy} declares a different fallback: '{s.fallback}'.",
                              "proxy_input_replaced", nodes)
        return Result(INSUFFICIENT, f"No traced {proxy} transformation for {qid}.", "proxy_input_replaced",
                      [n for n in [obs.node] if n])

    def _v_used_observed(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        scores = self.scores(qid, prop, f.run)
        nodes = [n for n in [obs.node] + [x for s in scores for x in (s.tx, s.node)] if n]
        if any(obs.node in s.missing for s in scores) or obs.effective == "Missing":
            return Result(CONTRADICTED, f"The {prop} of {qid} is missing; the ranking used a fallback value.",
                          "used_observed", nodes)
        if obs.effective == "Observed" and scores:
            used = scores[0].used
            if used is False:
                return Result(CONTRADICTED, f"The {prop} score was not used in ranking.", "used_observed", nodes)
            note = "" if used else " (no used-in-ranking flag; a scored property is assumed used)"
            return Result(SUPPORTED, f"The {prop} value {obs.value} {obs.unit} entered the ranking"
                          f"{self._untraced(obs)}{note}.", "used_observed", nodes)
        return Result(INSUFFICIENT, "No observation or score to check.", "used_observed", nodes)

    def _v_used_in_ranking(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        scores = self.scores(qid, prop, f.run)
        nodes = [n for n in [obs.node] + [x for s in scores for x in (s.tx, s.node)] if n]
        claimed = self._claimed_value(f, obs)
        if claimed is not None:
            if obs.value is None:
                return Result(CONTRADICTED, f"The claim gives a {prop} value, but {qid} has none.",
                              "used_in_ranking", nodes)
            if not close(claimed, obs.value, False):
                return Result(CONTRADICTED, f"The {prop} is {obs.value} {obs.unit}, not {claimed}.",
                              "used_in_ranking", nodes)
        if not scores:
            return Result(CONTRADICTED, f"No {prop} score exists for {qid} in this run: the property never "
                          "entered the ranking.", "used_in_ranking", nodes)
        s = scores[0]
        if s.used is False:
            why = f" ({prop} missing; fallback '{s.fallback}')" if obs.node in s.missing else ""
            return Result(CONTRADICTED, f"The {prop} score is marked not used in ranking{why}.",
                          "used_in_ranking", nodes)
        note = "" if s.used else " (no used-in-ranking flag; a score that exists is assumed used)"
        return Result(SUPPORTED, f"The {prop} score ({s.value}) was used in ranking{note}.", "used_in_ranking",
                      nodes)

    def _v_missing_not_ranked(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        scores = self.scores(qid, prop, f.run)
        nodes = [n for n in [obs.node] + [s.node for s in scores] if n]
        if obs.effective == "Observed":
            return Result(CONTRADICTED, f"The {prop} of {qid} has a value ({obs.value}){self._untraced(obs)}.",
                          "missing_not_ranked", nodes)
        if obs.effective == "Missing" and not any(s.used for s in scores):
            return Result(SUPPORTED, f"The {prop} is recorded as missing and no {prop} score was used in ranking.",
                          "missing_not_ranked", nodes)
        return Result(INSUFFICIENT, f"No {prop} record for {qid}.", "missing_not_ranked", nodes)

    def _v_score_backed(self, f):
        """Template explanations: the claim rests on a top score from observed inputs."""
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        scores = self.scores(qid, prop, f.run)
        if not scores:
            return Result(INSUFFICIENT, f"No {prop} score for {qid} in this run.", "score_backed",
                          [n for n in [obs.node] if n])
        s = scores[0]
        nodes = [n for n in (obs.node, s.tx, s.node) if n]
        if obs.effective == "Missing" or obs.node in s.missing:
            return Result(CONTRADICTED, f"The claim rests on a {prop} that is missing (fallback '{s.fallback}').",
                          "score_backed", nodes)
        if s.value is None or s.value <= f.args["min_score"]:
            return Result(CONTRADICTED, f"The {prop} score is {s.value}, not above {f.args['min_score']}.",
                          "score_backed", nodes)
        rule = f" under rule '{s.rule}'" if s.rule else ""
        return Result(SUPPORTED, f"{prop} = {obs.value} {obs.unit}{self._untraced(obs)} scores {s.value}{rule}.",
                      "score_backed", nodes)

    # -- rules: values, units and comparisons ------------------------------------------

    def _v_value(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        if obs.effective == "Missing":
            return Result(INSUFFICIENT, f"The {prop} of {qid} is missing in QMOF, so no value can be checked; "
                          "a 0.0 in the pipeline is a fallback, not a calculation.", "value", [obs.node])
        if obs.value is None:
            return Result(INSUFFICIENT, f"No {prop} record for {qid}.", "value")
        claimed = self._claimed_value(f, obs)
        unit_ok = f.args.get("unit") in (None, obs.unit) or f.args.get("unit") in TO_BASE
        if unit_ok and close(claimed, obs.value, f.args.get("approx")):
            return Result(SUPPORTED, f"The {prop} of {qid} is {obs.value:.4g} {obs.unit}{self._untraced(obs)}; "
                          f"the claim states {f.args['value']} {f.args.get('unit') or ''}.".rstrip(), "value",
                          [obs.node])
        return Result(CONTRADICTED, f"The {prop} of {qid} is {obs.value:.4g} {obs.unit}; the claim states "
                      f"{f.args['value']} {f.args.get('unit') or ''} (= {claimed:.4g} {obs.unit}).", "value",
                      [obs.node])

    def _v_score_value(self, f):
        """A stated score is checked against the recorded score; scores are quoted rounded, e.g. 0.47 for 0.4713."""
        qid, prop, claimed = f.materials[0], f.prop, f.args["value"]
        scores = [s for s in self.scores(qid, prop, f.run) if s.value is not None]
        if not scores:
            return Result(INSUFFICIENT, f"No {prop} score for {qid}.", "score_value")
        s = scores[0]
        ok = abs(claimed - s.value) <= 0.005 + 1e-9
        return Result(SUPPORTED if ok else CONTRADICTED,
                      f"The {prop} score of {qid} is {s.value:.4g}; the claim states {claimed:.4g}.", "score_value",
                      [n for n in (s.node, s.tx) if n])

    def _v_in_window(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        scores = self.scores(qid, prop, f.run)
        nodes = [n for n in [obs.node] + [s.tx for s in scores] if n]
        if obs.effective != "Observed":
            return Result(INSUFFICIENT, f"No {prop} value for {qid}.", "in_window", nodes)
        claimed = self._claimed_value(f, obs)
        if claimed is not None and not close(claimed, obs.value, False):
            return Result(CONTRADICTED, f"The {prop} is {obs.value} {obs.unit}, not {claimed}.", "in_window", nodes)
        lo, hi = f.args["lo"], f.args["hi"]
        rules = [s.rule for s in scores if s.rule]
        if rules and not any(f"{lo}<=bg<={hi}" in r for r in rules):
            return Result(CONTRADICTED, f"The scorer in this run uses '{rules[0]}', not a {lo}-{hi} window.",
                          "in_window", nodes)
        inside = lo <= obs.value <= hi
        return Result(SUPPORTED if inside else CONTRADICTED,
                      f"{prop} = {obs.value} {obs.unit} is {'inside' if inside else 'outside'} {lo}-{hi}.",
                      "in_window", nodes)

    def _v_below(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        if obs.effective != "Observed":
            return Result(INSUFFICIENT, f"No {prop} value for {qid}.", "below", [n for n in [obs.node] if n])
        unit = f.args.get("unit")
        threshold = f.args["threshold"] * (TO_BASE[unit][1] if unit in TO_BASE else 1.0)
        ok = obs.value < threshold
        return Result(SUPPORTED if ok else CONTRADICTED, f"{prop} = {obs.value:.4g} {obs.unit}{self._untraced(obs)} "
                      f"is {'below' if ok else 'not below'} {threshold:g}.", "below", [obs.node])

    def _v_compare(self, f):
        a, b = (self.obs(q, f.prop) for q in f.materials)
        nodes = [n for n in (a.node, b.node) if n]
        for q, o in zip(f.materials, (a, b)):
            if o.effective != "Observed":
                return Result(INSUFFICIENT, f"The {f.prop} of {q} is missing, so the comparison cannot be made.",
                              "compare", nodes)
        diff = a.value - b.value
        ok = diff > f.args["delta"] if f.args["op"] == "gt" else -diff > f.args["delta"]
        note = self._untraced(a) or self._untraced(b)
        return Result(SUPPORTED if ok else CONTRADICTED,
                      f"{f.materials[0]}: {a.value:.4g}, {f.materials[1]}: {b.value:.4g} {a.unit}{note}.",
                      "compare", nodes)

    def _v_extreme_in_run(self, f):
        picks = [(r, q) for r, q, _ in self.selections(f.run or "") if r <= f.args["k"]]
        if len(picks) < f.args["k"]:
            return Result(INSUFFICIENT, f"Run {f.run} with {f.args['k']} picks is not in the graph.",
                          "extreme_in_run")
        obs = {q: self.obs(q, f.prop) for _, q in picks}
        nodes = [o.node for o in obs.values() if o.node]
        if f.materials[0] not in obs:
            return Result(CONTRADICTED, f"{f.materials[0]} is not among the top {f.args['k']} picks.",
                          "extreme_in_run", nodes)
        if any(o.effective != "Observed" for o in obs.values()):
            return Result(INSUFFICIENT, f"Some picks have no {f.prop} value.", "extreme_in_run", nodes)
        pick = (min if f.args["extreme"] == "min" else max)(obs, key=lambda q: obs[q].value)
        listing = ", ".join(f"{q} {o.value:.3f}" for q, o in obs.items())
        return Result(SUPPORTED if pick == f.materials[0] else CONTRADICTED,
                      f"{f.prop} of the top {f.args['k']}: {listing}; the {f.args['extreme']} is {pick}.",
                      "extreme_in_run", nodes)

    def _v_rank(self, f):
        picks = self.selections(f.run or "")
        if not picks:
            return Result(INSUFFICIENT, f"Run {f.run} is not in the graph.", "rank")
        at = [(q, sel) for r, q, sel in picks if r == f.args["rank"]]
        if not at:
            return Result(INSUFFICIENT, f"No rank {f.args['rank']} in run {f.run}.", "rank")
        q, sel = at[0]
        return Result(SUPPORTED if q == f.materials[0] else CONTRADICTED,
                      f"Rank {f.args['rank']} of {f.run} is {q}.", "rank", [sel])

    # -- rules: evidence type and method -------------------------------------------------

    def _v_evidence_type(self, f):
        qid, prop, claimed = f.materials[0], f.prop, f.args["type"]
        if f.args.get("target") == "score" or prop in SCORE_ONLY:
            scores = self.scores(qid, prop, f.run) or self.scores(qid, prop)
            if not scores:
                return Result(INSUFFICIENT, f"No {prop} score for {qid}.", "evidence_type")
            s = scores[0]
            nodes = [n for n in (s.node, s.tx) if n]
            if s.evidence is None:
                return Result(INSUFFICIENT, f"The graph does not record how the {prop} score was produced.",
                              "evidence_type", nodes)
            if claimed == "Predicted" and s.evidence != "Predicted" and s.rule and not LEARNED.search(s.rule):
                return Result(CONTRADICTED, f"The {prop} score is a {s.evidence} from rule '{s.rule}', "
                              "not a trained model.", "evidence_type", nodes)
            if claimed != s.evidence:
                return Result(CONTRADICTED, f"The {prop} score is {s.evidence}, not {claimed}"
                              + (f" (rule '{s.rule}')" if s.rule else "") + ".", "evidence_type", nodes)
            inp = f.args.get("input")
            if inp and observation_iri(qid, inp) not in s.used_inputs:
                return Result(CONTRADICTED, f"The {prop} transformation does not use {inp}.", "evidence_type", nodes)
            return Result(SUPPORTED, f"The {prop} score is {s.evidence}" + (f", derived from {inp}" if inp else "")
                          + (f" (rule '{s.rule}')" if s.rule else "") + ".", "evidence_type", nodes)
        obs = self.obs(qid, prop)
        if obs.node is None or obs.evidence is None:
            return Result(INSUFFICIENT, f"The graph does not record the evidence type of the {prop} of {qid}.",
                          "evidence_type", [n for n in [obs.node] if n])
        claimed_v = self._claimed_value(f, obs)
        if claimed_v is not None and (obs.value is None or not close(claimed_v, obs.value, False)):
            return Result(CONTRADICTED, f"The {prop} is {obs.value} {obs.unit}, not {claimed_v}.",
                          "evidence_type", [obs.node])
        fn = f.args.get("functional")
        if fn and fn.lower() not in (obs.field or "").lower():
            return Result(CONTRADICTED, f"The {prop} comes from '{obs.field}', not {fn}.", "evidence_type",
                          [obs.node])
        if claimed != obs.evidence:
            return Result(CONTRADICTED, f"The {prop} of {qid} is {obs.evidence} (from '{obs.field}'), "
                          f"not {claimed}.", "evidence_type", [obs.node])
        return Result(SUPPORTED, f"The {prop} of {qid} is {obs.evidence}, from '{obs.field}'.", "evidence_type",
                      [obs.node])

    def _v_prediction_exists(self, f):
        qid, prop = f.materials[0], f.prop
        obs = self.obs(qid, prop)
        if obs.evidence == "Predicted":
            return self._v_value(f)
        what = f" The graph holds a {obs.evidence} value ({obs.value} {obs.unit}), a different quantity." \
            if obs.evidence and obs.value is not None else ""
        return Result(INSUFFICIENT, f"No model prediction of {prop} for {qid} is in the graph.{what}",
                      "prediction_exists", [n for n in [obs.node] if n])

    # -- rules: record conflicts ------------------------------------------------------------

    def _v_cif_agreement(self, f):
        qid = f.materials[0]
        meta, cif = self.obs(qid, "density"), self.obs(qid, "density_cif")
        nodes = [n for n in (meta.node, cif.node) if n]
        if meta.value is None or cif.value is None:
            return Result(INSUFFICIENT, f"No metadata or CIF density for {qid}.", "cif_agreement", nodes)
        rel = abs(meta.value - cif.value) / cif.value
        agree = rel <= f.args["tol"]
        verdict = SUPPORTED if agree == f.args["agree"] else CONTRADICTED
        return Result(verdict, f"Metadata {meta.value:.4f} vs CIF {cif.value:.4f} g/cm3 "
                      f"(difference {rel:.2%}): they {'agree' if agree else 'differ'}. Both come from the same "
                      "relaxed structure, so this is a consistency check.", "cif_agreement", nodes)

    def _v_record_conflict(self, f):
        a, b = f.materials
        oa, ob = self.obs(a, f.prop), self.obs(b, f.prop)
        nodes = [material_iri(a), material_iri(b)] + [n for n in (oa.node, ob.node) if n]
        if a == b:
            return Result(INSUFFICIENT, "Both records name the same QMOF ID.", "record_conflict", nodes)
        fa, fb = self.g.value(material_iri(a), QA.formula), self.g.value(material_iri(b), QA.formula)
        return Result(CONTRADICTED, f"{a} and {b} are distinct qa:Material records (formulas {fa}, {fb}); "
                      "different values for different structures are not a record conflict.", "record_conflict",
                      nodes)

    def _v_same_material(self, f):
        a, b = f.materials
        nodes = [material_iri(a), material_iri(b)]
        diffs = []
        for prop in ("density", "band_gap"):
            oa, ob = self.obs(a, prop), self.obs(b, prop)
            if oa.value is not None and ob.value is not None and not close(oa.value, ob.value, False):
                diffs.append(f"{prop} {oa.value:.3f} vs {ob.value:.3f}")
                nodes += [oa.node, ob.node]
        if diffs:
            return Result(CONTRADICTED, f"Distinct QMOF records with different properties ({'; '.join(diffs)}); "
                          "a shared formula does not make them the same structure.", "same_material", nodes)
        return Result(INSUFFICIENT, "No property differs, but nothing in the graph states they are the same.",
                      "same_material", nodes)

    def _v_functional_conflict(self, f):
        qid = f.materials[0]
        obs = self.obs(qid, "band_gap")
        have = {fn for fn in (f.args["f1"], f.args["f2"]) if fn.lower() in (obs.field or "").lower()}
        missing = {f.args["f1"], f.args["f2"]} - have
        return Result(INSUFFICIENT, f"The graph holds no {', '.join(sorted(missing))} band gap for {qid}, so "
                      "the two cannot be compared.", "functional_conflict", [n for n in [obs.node] if n])

    def _v_cross_run_conflict(self, f):
        qid, prop = f.materials[0], f.prop
        scores = [s for s in self.scores(qid, prop) if s.tx is not None]
        runs = {s.run for s in scores}
        if len(runs) < 2:
            return Result(INSUFFICIENT, f"Fewer than two traced runs use the {prop} of {qid}.",
                          "cross_run_conflict", [s.node for s in scores])
        used = {o for s in scores for o in s.used_inputs if o == observation_iri(qid, prop)}
        nodes = list(used) + [s.tx for s in scores]
        if len(used) == 1:
            obs = self.obs(qid, prop)
            return Result(CONTRADICTED, f"All {len(runs)} traced runs use the same {prop} observation "
                          f"({obs.value} {obs.unit}); there is one record, not two.", "cross_run_conflict", nodes)
        return Result(INSUFFICIENT, "The runs do not share a traced observation.", "cross_run_conflict", nodes)

    # -- rules: application claims ---------------------------------------------------------

    def _v_application(self, f):
        aspect = f.args["aspect"].replace("_", " ")
        qid = f.materials[0] if f.materials else "the material"
        if f.prop:
            obs = self.obs(qid, f.prop)
            if obs.effective == "Observed":
                if obs.value < 0.3:
                    return Result(CONTRADICTED, f"{f.prop} = {obs.value}{self._untraced(obs)} indicates low "
                                  f"{aspect}.", "application", [obs.node])
                if obs.value >= 0.5:
                    return Result(SUPPORTED, f"{f.prop} = {obs.value} indicates high {aspect}.", "application",
                                  [obs.node])
            if obs.node is not None:
                return Result(INSUFFICIENT, f"The {f.prop} of {qid} is {obs.effective or 'unknown'}; {aspect} "
                              "cannot be assessed.", "application", [obs.node])
        because = f.args.get("because")
        extra = f" The cited {because} is a structural property, not evidence of {aspect}." if because else ""
        return Result(INSUFFICIENT, f"The graph holds no evidence about {aspect}: QMOF records computed "
                      f"electronic and structural properties only.{extra}", "application")


# -- writing results back into the graph ------------------------------------------------------

def add_verifier_agent(g: Graph) -> None:
    g.add((VERIFIER_AGENT, RDF.type, PROV.Agent))
    g.add((VERIFIER_AGENT, RDF.type, PROV.SoftwareAgent))
    g.add((VERIFIER_AGENT, RDFS.label, Literal(VERIFIER_VERSION)))


def add_result(g: Graph, claim_id: str, frame: ClaimFrame, result: Result, snapshot: str) -> URIRef:
    from evidence import _iri
    add_verifier_agent(g)
    claim, vr = _iri("claim", claim_id), _iri("verification", claim_id, VERIFIER_VERSION)
    g.add((claim, RDF.type, QA.Claim))
    g.add((claim, QA.text, Literal(frame.text)))
    g.add((claim, QA.claimType, CLAIM_TYPE_IRI.get(frame.claim_type, QA.PropertyClaim)))
    for q in frame.materials:
        g.add((claim, QA.aboutMaterial, material_iri(q)))
    g.add((vr, RDF.type, QA.VerificationResult))
    g.add((vr, QA.verifies, claim))
    g.add((vr, QA.verdict, VERDICT_IRI[result.verdict]))
    g.add((vr, QA.reason, Literal(result.reason)))
    g.add((vr, QA.ruleVersion, Literal(f"{VERIFIER_VERSION}#{result.rule}")))
    g.add((vr, QA.graphSnapshot, Literal(snapshot)))
    g.add((vr, PROV.wasAttributedTo, VERIFIER_AGENT))
    for node in dict.fromkeys(n for n in result.inspected if n is not None):
        g.add((vr, QA.inspected, node))
    return vr
