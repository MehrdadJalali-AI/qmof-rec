"""Export one QMOF-Rec run as an interactive provenance-graph page.

Builds the RDF graph for the top-k selections of one run with build_graph.py,
adds pilot-set claims about those materials with their (labeller-1 expert)
VerificationResults, validates everything with shapes.ttl, and writes a
self-contained HTML viewer (SVG plate + Turtle).

    python3 audit/graph/export_viewer.py TRACES OUT.html \
        --run "q3_lightweight_storage|seed50|ParetoCrowding" --top 3 \
        --cases MISS-01,MISS-02,MISS-03,EVID-04,EVID-05
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rdflib import RDF, RDFS, BNode, Literal, URIRef

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_graph import (  # noqa: E402
    PROV, QA, QUDT, build_graph, graph_snapshot_hash, material_iri,
    observation_iri, run_iri, score_iri, transformation_iri, validate,
)

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot" / "pilot_cases.jsonl"
TEMPLATE = HERE / "viewer_template.html"

VERDICTS = {"supported": QA.Supported, "contradicted": QA.Contradicted,
            "insufficient_evidence": QA.InsufficientEvidence}
CLAIM_TYPES = {"computation": QA.ComputationClaim, "property": QA.PropertyClaim,
               "application": QA.ApplicationClaim}
LABELLER = QA["agent/labeller-1"]

# Viewer layout
OBS_ROWS = ["band_gap", "density", "void_fraction"]
TX_ROWS = ["band_gap", "density", "stability", "semantic_relevance", "proxy_s", "proxy_a"]
COLX = {"Material": 90, "PropertyObservation": 286, "Transformation": 482, "Score": 678,
        "Selection": 874, "Claim": 1070, "VerificationResult": 1266}
ROW, LANE_TOP, LANE_GAP, WIDTH = 46, 150, 92, 1376
PROP_LABEL = {"band_gap": "HSE06 band gap", "density": "Density", "void_fraction": "Void fraction",
              "stability": "Stability proxy", "semantic_relevance": "Semantic relevance",
              "proxy_s": "Proxy S", "proxy_a": "Proxy A"}
SCORE_LABEL = {"band_gap": "Band-gap score", "density": "Density score"}
UNIT_TXT = {"EV": "eV", "GM-PER-CentiM3": "g/cm³", "UNITLESS": ""}
VOCAB = ["Computed", "HeuristicProxy", "Observed", "Missing", "ComputationClaim",
         "PropertyClaim", "Supported", "Contradicted", "InsufficientEvidence"]


def short(term) -> str:
    s = str(term)
    for pre, base in (("qa:", str(QA)), ("prov:", str(PROV)), ("qudt:", str(QUDT)),
                      ("unit:", "http://qudt.org/vocab/unit/"),
                      ("rdfs:", str(RDFS)), ("rdf:", str(RDF))):
        if s.startswith(base):
            return pre + s[len(base):]
    return s


def add_claims(g, cases, run_id, k_ids, snapshot):
    """Add Claim + VerificationResult nodes for pilot cases (labeller-1 expert labels)."""
    g.add((LABELLER, RDF.type, PROV.Agent))
    g.add((LABELLER, RDF.type, PROV.Person))
    g.add((LABELLER, RDFS.label, Literal("M. Jalali (labeller 1, expert)")))
    for c in cases:
        cid = c["case_id"]
        claim, vr = QA[f"claim/{cid}"], QA[f"verification/{cid}"]
        qid = c["qmof_ids"][0]
        g.add((claim, RDF.type, QA.Claim))
        g.add((claim, QA.text, Literal(c["claim"])))
        g.add((claim, QA.claimType, CLAIM_TYPES[c["claim_type"]]))
        g.add((claim, QA.aboutMaterial, material_iri(qid)))
        ctx = c.get("context") or ""
        if ctx.startswith(run_id):
            g.add((claim, QA.aboutRun, run_iri(run_id)))
        elif ctx:
            g.add((claim, RDFS.comment, Literal(f"Pilot context {ctx}; claim is about the material record, "
                                               "which is the same in every run.")))
        g.add((vr, RDF.type, QA.VerificationResult))
        g.add((vr, QA.verifies, claim))
        g.add((vr, QA.verdict, VERDICTS[c["labeller_1_verdict"]]))
        g.add((vr, QA.reason, Literal(c["labeller_1_rationale"])))
        g.add((vr, QA.ruleVersion, Literal(f"{c['pilot_version']} expert label (labeller 1)")))
        g.add((vr, QA.graphSnapshot, Literal(snapshot)))
        g.add((vr, PROV.wasAttributedTo, LABELLER))
        for ev in c["evidence"]:
            if ev["kind"] == "metadata":
                q, prop = ev["ref"].split(".", 1)
                g.add((vr, QA.inspected, observation_iri(q, prop)))
            elif ev["kind"] == "trace":
                ctx_part, prop = ev["ref"].rsplit("/", 1)
                if ctx_part.rsplit("|", 1)[0] == run_id:
                    g.add((vr, QA.inspected, transformation_iri(run_id, qid, prop)))
                    g.add((vr, QA.inspected, score_iri(run_id, qid, prop)))
                g.add((vr, QA.inspected, observation_iri(qid, prop)))


def to_viewer(g, run_id, picks):
    """Turn the rdflib graph into the viewer's node/edge lists with a lane layout."""
    lane_of = {material_iri(q): i for i, q in enumerate(picks)}
    lane_y = {i: LANE_TOP + i * (ROW * (len(TX_ROWS) - 1) + LANE_GAP) for i in lane_of.values()}
    vocab = {QA[v] for v in VOCAB}

    def mat_of(s):
        if (s, RDF.type, QA.Material) in g:
            return s
        if (s, RDF.type, QA.Transformation) in g:  # .../tx/<run>/<qmof_id>/<prop>
            return material_iri(str(s).rsplit("/", 2)[1])
        for p in (QA.ofMaterial, QA.aboutMaterial):
            m = g.value(s, p)
            if m is not None:
                return m
        claim = g.value(s, QA.verifies)
        return mat_of(claim) if claim is not None else None

    claim_rows: dict[URIRef, int] = {}
    nodes, ids = [], set()
    for s in sorted(set(g.subjects(RDF.type, None)), key=str):
        if isinstance(s, BNode) or s in vocab:
            continue
        types = sorted(short(t) for t in g.objects(s, RDF.type))
        cls = next((t[3:] for t in types if t.startswith("qa:")), "Agent")
        prop = str(g.value(s, QA.propertyName) or "")
        m = mat_of(s)
        lane = lane_of.get(m)
        y0 = lane_y.get(lane, 0)
        x, y, t, sub, kind = COLX.get(cls, 0), y0, "", "", "entity"
        if cls == "Material":
            y, t, sub = y0 + ROW * 2.5, str(g.value(s, QA.qmofId)), str(g.value(s, QA.formula) or "")
        elif cls == "PropertyObservation":
            # band gap and density sit level with their transformations
            y, t = y0 + ROW * {"band_gap": 0, "density": 1, "void_fraction": 3}[prop], PROP_LABEL[prop]
            v = g.value(s, QA.hasValue)
            if v is not None:
                num = float(g.value(v, QUDT.numericValue))
                sub = f"{num:.3f} {UNIT_TXT.get(short(g.value(v, QUDT.unit))[5:], '')}".strip()
            else:
                sub = "missing (no value)"
        elif cls == "Transformation":
            kind = "activity"
            rule = str(g.value(s, QA.rule))
            name = rule.split(":")[0].split(" (")[0]
            y, t = y0 + ROW * TX_ROWS.index(str(s).rsplit("/", 1)[1]), name if len(name) <= 21 else name[:20] + "…"
            sub = "fallback" if g.value(s, QA.fallbackPolicy) else ""
        elif cls == "Score":
            y, t = y0 + ROW * TX_ROWS.index(prop), SCORE_LABEL.get(prop, PROP_LABEL[prop])
            val = g.value(s, QA.scoreValue)
            sub = f"{float(val):.3f}" if val is not None else "none"
            if g.value(s, QA.usedInRanking) == Literal(False):
                sub += " · not ranked"
        elif cls == "Selection":
            y, t = y0 + ROW * 2.5, f"Rank {g.value(s, QA.rank)}"
        elif cls in ("Claim", "VerificationResult"):
            claim = s if cls == "Claim" else g.value(s, QA.verifies)
            if claim not in claim_rows:
                claim_rows[claim] = sum(1 for c in claim_rows if mat_of(c) == m)
            y = y0 + ROW * 0.5 + claim_rows[claim] * ROW * 1.6
            cid = str(claim).rsplit("/", 1)[1]
            if cls == "Claim":
                t, sub = cid, short(g.value(s, QA.claimType))[3:].replace("Claim", "").lower() + " claim"
            else:
                t = {"Supported": "Supported", "Contradicted": "Contradicted",
                     "InsufficientEvidence": "Insufficient evidence"}[short(g.value(s, QA.verdict))[3:]]
                sub = f"{cid} · expert label"
        elif cls == "Source":
            x, y, t, sub = 286, 50, "QMOF snapshot", "sha256 " + str(g.value(s, QA.sha256))[:10] + "…"
        elif cls == "RecommendationRun":
            kind = "activity"
            x, y, t, sub = 874, 50, str(g.value(s, QA.queryId)), f"{g.value(s, QA.method)} · seed {g.value(s, QA.seed)}"
        else:  # agents
            kind, y = "agent", 50
            label = str(g.value(s, RDFS.label))
            x, t = {QA["agent/qmof-database"]: (90, "QMOF database"), QA["agent/qmof-rec"]: (580, "QMOF-Rec"),
                    LABELLER: (1266, "Labeller 1 (expert)")}[s]
            sub = ""
        props = []
        for p, o in sorted(g.predicate_objects(s), key=lambda po: (short(po[0]), str(po[1]))):
            if p == RDF.type:
                continue
            if isinstance(o, BNode):
                o_txt = f"{g.value(o, QUDT.numericValue)} {short(g.value(o, QUDT.unit))}"
            else:
                o_txt = short(o)
            props.append([short(p), o_txt])
        nid = short(s)
        ids.add(nid)
        nodes.append({"id": nid, "cls": cls, "kind": kind, "t": t, "s": sub, "x": x, "y": round(y),
                      "types": types, "props": props, "mat": short(m) if m is not None else ""})

    last = max(n["y"] for n in nodes)
    for i, v in enumerate(VOCAB):
        nodes.append({"id": "qa:" + v, "cls": "Vocabulary", "kind": "term", "t": v, "s": "",
                      "x": round(152 + i * (1266 - 152) / (len(VOCAB) - 1)), "y": last + 74 + 24 * (i % 2),
                      "types": ["skos:Concept"], "props": [], "mat": ""})
        ids.add("qa:" + v)

    edges = []
    for s, p, o in g:
        if p in (RDF.type,) or isinstance(o, (BNode, Literal)):
            continue
        a, b = short(s), short(o)
        if a in ids and b in ids:
            edges.append({"s": a, "p": short(p), "o": b, "v": o in vocab})
    edges.sort(key=lambda e: (e["s"], e["p"], e["o"]))
    return {"nodes": nodes, "edges": edges, "triples": len(g), "H": last + 140, "W": WIDTH}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("traces", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--run", default="q3_lightweight_storage|seed50|ParetoCrowding")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--cases", default="MISS-01,MISS-02,MISS-03,EVID-04,EVID-05")
    ap.add_argument("--ttl", type=Path, help="also write the graph as Turtle")
    args = ap.parse_args(argv)

    records = []
    with args.traces.open(encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["run_id"] == args.run and r["rank"] <= args.top:
                records.append(r)
    if not records:
        raise SystemExit(f"no trace records for run {args.run!r}")
    picks = [r["qmof_id"] for r in sorted(records, key=lambda r: r["rank"])]
    picks = list(dict.fromkeys(picks))

    g = build_graph(records)
    snapshot = graph_snapshot_hash(g)
    wanted = [c.strip() for c in args.cases.split(",") if c.strip()]
    cases = {}
    with PILOT.open(encoding="utf-8") as fh:
        for line in fh:
            c = json.loads(line)
            if c["case_id"] in wanted:
                cases[c["case_id"]] = c
    missing = [c for c in wanted if c not in cases]
    if missing:
        raise SystemExit(f"unknown pilot cases: {missing}")
    for c in cases.values():
        if c["qmof_ids"][0] not in picks:
            raise SystemExit(f"{c['case_id']} is about {c['qmof_ids'][0]}, not one of the picks {picks}")
    add_claims(g, [cases[c] for c in wanted], args.run, picks, snapshot)

    ok, report = validate(g)
    if not ok:
        print(report, file=sys.stderr)
        return 1

    data = to_viewer(g, args.run, picks)
    ttl = g.serialize(format="turtle")
    if args.ttl:
        args.ttl.write_text(ttl, encoding="utf-8")
    html = TEMPLATE.read_text(encoding="utf-8")
    fill = {"__RUN__": args.run, "__K__": str(args.top), "__CODE__": (records[0].get("code_version") or "?")[:8],
            "__CASES__": ", ".join(wanted), "__SNAP__": snapshot[:16] + "…"}
    for k, v in fill.items():
        html = html.replace(k, v.replace("&", "&amp;").replace("<", "&lt;"))
    html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    html = html.replace("__TTL__", json.dumps(ttl, ensure_ascii=False).replace("</", "<\\/"))
    args.out.write_text(html, encoding="utf-8")
    print(f"{args.out}: {data['triples']} triples, {len(data['nodes'])} nodes, "
          f"{len(data['edges'])} links, SHACL conforms, snapshot {snapshot[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
