#!/usr/bin/env python3
"""Build the held-out claim set: new materials, new runs, new wording.

None of the materials appear in the pilot set, run-specific claims use runs
whose top 5 contains no pilot material, and every sentence is phrased
differently from the pilot templates. The verifier was not developed on these
claims; the set was frozen before its first evaluation, and the extraction
rules must not be tuned on it (that would make it a development set).

Labels are constructed: each claim is built to be true, false or unverifiable
from the frozen data, and the label records that design. They are a reference
for extraction and rule coverage; a human check of the labels is still needed
before they count as gold.

    python3 audit/heldout/build_heldout_set.py TRACES.jsonl
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "audit" / "verifier"))
from evidence import CIF_DIR, cif_density, finite, load_metadata  # noqa: E402

PILOT = ROOT / "audit" / "pilot" / "pilot_cases.jsonl"
OUT = HERE / "heldout_cases.jsonl"
S, C, I = "supported", "contradicted", "insufficient_evidence"
QUERY_WORDS = {"q1_co2_adsorption": "CO2 adsorption", "q2_photocatalysis": "photocatalysis",
               "q3_lightweight_storage": "lightweight-storage", "q4_balanced_discovery": "balanced discovery",
               "q5_insulating_frameworks": "insulating frameworks"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("traces", type=Path)
    args = ap.parse_args(argv)

    pilot = {q for line in PILOT.open() for q in json.loads(line)["qmof_ids"]}
    meta = load_metadata()
    runs = defaultdict(dict)
    recs = {}
    for line in args.traces.open():
        r = json.loads(line)
        runs[r["run_id"]][r["rank"]] = r["qmof_id"]
        recs[(r["run_id"], r["qmof_id"], r["property"])] = r
    clean_runs = sorted(k for k, v in runs.items() if not set(v.values()) & pilot and len(v) >= 5
                        and k.split("|")[2] in ("Random", "SemanticOnly", "LEA", "TOPSIS", "ParetoCrowding"))
    rng = random.Random(2026)
    rng.shuffle(clean_runs)

    def ctx(qid):
        for run in clean_runs:
            for rank, q in runs[run].items():
                if q == qid:
                    return f"{run}|rank{rank}"
        return None

    fresh = sorted({q for run in clean_runs for q in runs[run].values()})
    bg = lambda q: finite(meta[q]["band_gap"])  # noqa: E731
    den = lambda q: finite(meta[q]["density"])  # noqa: E731
    missing = [q for q in fresh if bg(q) is None]
    observed = [q for q in fresh if bg(q) is not None and den(q) is not None]
    rng.shuffle(missing)
    rng.shuffle(observed)
    cases = []

    def add(cat, claim, ctype, qids, label, context=None, evidence=None):
        cases.append({"case_id": f"HO-{cat[:4].upper()}-{sum(c['category'] == cat for c in cases) + 1:02d}",
                      "category": cat, "claim": claim, "claim_type": ctype, "qmof_ids": qids,
                      "context": context, "evidence": evidence or [], "expected_verdict": label,
                      "label_source": "constructed", "heldout_version": "heldout_v1"})

    def ev_run(context):
        return [{"kind": "trace", "ref": context}] if context else []

    # -- missing inputs and fallbacks -----------------------------------------
    cat = "missing_inputs_fallbacks"
    m1, m2, m3, m4 = missing[:4]
    o1, o2 = observed[:2]

    def trace(qid, prop):
        run = "|".join(ctx(qid).split("|")[:3])
        return recs.get((run, qid, prop), {})

    # labels for computation claims come from the traced record itself
    t = trace(m1, "band_gap")
    lab = S if "0.0" in (t.get("fallback_policy") or "") and float(t.get("output_score") or 0) == 0.0 else C
    add(cat, f"Because no HSE06 band gap is recorded for {m1}, its band-gap score was given a value of zero.",
        "computation", [m1], lab, ctx(m1), ev_run(ctx(m1)))
    add(cat, f"{m2} was ranked using a measured band gap.", "computation", [m2], C, ctx(m2), ev_run(ctx(m2)))
    add(cat, f"The band gap of {m3} is 0.0 eV according to QMOF.", "property", [m3], I, ctx(m3))
    run4 = ctx(m4)
    add(cat, f"In the {run4.split('|')[0]} ranking, the band-gap term for {m4} counted towards its final score.",
        "computation", [m4], S if trace(m4, "band_gap").get("used_in_ranking") else C, run4, ev_run(run4))
    lab = S if "band_gap: replaced by 0.0" in (trace(m1, "proxy_a").get("fallback_policy") or "") else C
    add(cat, f"Proxy A for {m1} substituted 0.0 for the band gap, which is missing.", "computation", [m1], lab,
        ctx(m1), ev_run(ctx(m1)))
    r1 = ctx(o1).split("|")
    add(cat, f"The band gap of {o1} ({bg(o1):.3f} eV) entered the {QUERY_WORDS[r1[0]]} {r1[2]} ranking "
        f"(seed {r1[1][4:]}).", "computation", [o1], S if trace(o1, "band_gap").get("used_in_ranking") else C,
        ctx(o1), ev_run(ctx(o1)))
    add(cat, f"The porosity of {o2} contributed to its rank in the {QUERY_WORDS[ctx(o2).split('|')[0]]} query.",
        "computation", [o2], C, ctx(o2), ev_run(ctx(o2)))
    add(cat, f"Proxy S for {o2} used the default density of 2.0 g/cm3 because its density is missing.",
        "computation", [o2], C, ctx(o2))

    # -- evidence type and method --------------------------------------------
    cat = "evidence_type"
    o3, o4, o5, o6, o7, o8 = observed[2:8]
    add(cat, f"The density reported for {o3} ({den(o3):.3f} g/cm3) was computed from the QMOF relaxed structure.",
        "property", [o3], S, ctx(o3))
    add(cat, f"The band gap of {o4} was obtained by experiment.", "property", [o4], C, ctx(o4))
    add(cat, f"{o5}'s band gap comes from an HSE06 calculation.", "property", [o5], S, ctx(o5))
    add(cat, f"The stability score of {o6} reflects measured thermal stability.", "property", [o6], C, ctx(o6),
        ev_run(ctx(o6)))
    add(cat, f"The stability score of {o7} is a density-based heuristic.", "computation", [o7], S, ctx(o7),
        ev_run(ctx(o7)))
    add(cat, f"Proxy A for {o8} is the output of a neural network.", "computation", [o8], C, ctx(o8),
        ev_run(ctx(o8)))
    add(cat, f"The relevance score of {o3} is computed from learned text embeddings.", "computation", [o3], C,
        ctx(o3), ev_run(ctx(o3)))
    add(cat, f"A GNN predicts a band gap of {bg(o4) + 0.4:.1f} eV for {o4}.", "property", [o4], I, ctx(o4))

    # -- numerical comparison and units -----------------------------------------
    cat = "numerical_comparison"
    a, b = observed[8:10]
    lo, hi = sorted((a, b), key=den)
    add(cat, f"{lo} is lighter (lower density) than {hi}.", "property", [lo, hi], S)
    add(cat, f"{hi} has a smaller density than {lo}.", "property", [hi, lo], C)
    wide, narrow = sorted(observed[10:12], key=bg, reverse=True)
    add(cat, f"The band gap of {wide} is wider than that of {narrow}.", "property", [wide, narrow], S)
    c1 = observed[12]
    add(cat, f"The density of {c1} is roughly {den(c1) * 1000:.0f} kg/m3.", "property", [c1], S)
    add(cat, f"The density of {c1} is {den(c1):.3f} kg/m3.", "property", [c1], C)
    run = next(r for r in clean_runs if r.split("|")[2] in ("LEA", "TOPSIS", "Random")
               and all(bg(runs[r][k]) is not None for k in range(1, 6)))
    picks = [runs[run][k] for k in range(1, 6)]
    q, seed, method = run.split("|")[0], run.split("|")[1][4:], run.split("|")[2]
    narrowest = min(picks, key=bg)
    other = next(p for p in picks if p != narrowest)
    add(cat, f"{narrowest} has the narrowest band gap of the top five {method} picks for the {QUERY_WORDS[q]} query "
        f"(seed {seed}).", "property", picks, S, run, [{"kind": "ranking", "ref": run}])
    heaviest = max(picks, key=den)
    not_heaviest = next(p for p in picks if p != heaviest)
    add(cat, f"{not_heaviest} has the highest density of the five {method} picks for the {QUERY_WORDS[q]} query "
        f"(seed {seed}).", "property", picks, C, run, [{"kind": "ranking", "ref": run}])
    add(cat, f"{other} has a narrower band gap than {m2}.", "property", [other, m2], I)

    # -- record conflicts ---------------------------------------------------------
    cat = "record_conflicts"
    with_cif = [q for q in observed[13:] if (CIF_DIR / f"{q}.cif").exists()][:3]
    for qid in with_cif[:2]:
        add(cat, f"{qid}'s metadata density matches its CIF-derived density within 1%.", "property", [qid],
            S if abs(den(qid) - cif_density(CIF_DIR / f"{qid}.cif")) / den(qid) <= 0.01 else C)
    q3 = with_cif[2]
    add(cat, f"The CIF of {q3} gives a density that disagrees with its recorded density.", "property", [q3],
        C if abs(den(q3) - cif_density(CIF_DIR / f"{q3}.cif")) / den(q3) <= 0.01 else S)
    by_formula = defaultdict(list)
    for qid, row in meta.items():
        by_formula[row["formula"]].append(qid)
    pair = next(v for k, v in sorted(by_formula.items()) if len(v) == 2 and not set(v) & pilot
                and all(den(x) is not None and bg(x) is not None for x in v) and abs(den(v[0]) - den(v[1])) > 0.01)
    f = meta[pair[0]]["formula"]
    add(cat, f"{pair[0]} and {pair[1]}, which share the formula {f}, are duplicate entries of one material.",
        "property", list(pair), C)
    add(cat, f"QMOF lists conflicting band gaps for {f}: {pair[0]} has {bg(pair[0]):.2f} eV and {pair[1]} has "
        f"{bg(pair[1]):.2f} eV.", "property", list(pair), C)
    multi = next(qid for qid in observed if sum(qid in runs[r].values() for r in clean_runs) >= 2)
    r_a, r_b = [r for r in clean_runs if multi in runs[r].values()][:2]
    add(cat, f"The band gap of {multi} differs between the {r_a} and {r_b} rankings.", "computation", [multi], C,
        None, [{"kind": "trace", "ref": r_a}, {"kind": "trace", "ref": r_b}])
    add(cat, f"The PBE and HSE06 band gaps of {o5} disagree.", "property", [o5], I)
    first = runs[run][1]
    add(cat, f"{first} was placed first by {method} for the {QUERY_WORDS[q]} query (seed {seed}).", "computation",
        [first], S, run, [{"kind": "ranking", "ref": run}])

    # -- unsupported application claims ---------------------------------------------
    cat = "unsupported_application"
    apps = [
        ("{q} would be an excellent membrane for CO2/N2 separation.", I),
        ("{q} has been synthesised in the lab.", I),
        ("{q} is suitable for visible-light photocatalysis.", I),
        ("{q} has high porosity.", I),
        ("{q} is water-stable.", I),
        ("{q} is thermally stable up to 400 °C.", I),
        ("{q} is electrically conductive.", I),
    ]
    for (tmpl, lab), qid in zip(apps, observed[20:27]):
        add(cat, tmpl.format(q=qid), "application", [qid], lab, ctx(qid))
    w = next(qid for qid in observed[27:] if 1.0 <= bg(qid) <= 3.5)
    add(cat, f"The band gap of {w} ({bg(w):.2f} eV) falls in the 1.0-3.5 eV range used for scoring.",
        "computation", [w], S, ctx(w))

    with OUT.open("w", encoding="utf-8") as fh:
        for c in cases:
            fh.write(json.dumps(c) + "\n")
    labels = defaultdict(int)
    for c in cases:
        labels[c["expected_verdict"]] += 1
    print(f"{len(cases)} held-out cases -> {OUT}  {dict(labels)}")
    overlap = {q for c in cases for q in c["qmof_ids"]} & pilot
    assert not overlap, overlap
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
