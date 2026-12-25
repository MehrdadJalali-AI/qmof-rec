#!/usr/bin/env python3
"""Recompute the numbers stated in the manuscript from the stored results.

Runs in the repository (audit/article/) and in the released package, where the audit code is in code/.

    python3 check_numbers.py MAIN.tex

Each check builds the expected phrase from the data and looks for it in the text.
"""
import csv, gzip, json, re, sys
from collections import Counter
from pathlib import Path
H = Path(__file__).resolve().parent
def F(p):
    """Find a file in the package layout or in the repository layout."""
    p = str(p)
    for q in (H / p, H.parent / "results" / Path(p).name, H.parents[1] / p.removeprefix("code/")):
        if q.exists(): return q
    raise FileNotFoundError(p)
tex = " ".join(re.sub(r"\\tbc\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "", Path(sys.argv[1]).read_text()).split())
J = lambda p: json.loads(F(p).read_text())
bad, n = [], 0
def has(s, count=None):
    global n; n += 1; s = " ".join(s.split())
    k = tex.count(s)
    if k == 0 or (count and k < count): bad.append((s, k))
an, fa, to, sc, cl = (J(f"analyses/{x}.json") for x in ("anatomy", "fault", "tol", "scale", "clustered"))
# catalogue and utility
N, mg, b = an["n"], an["missing_gap"], an["missing_gap_by_density_bin"]
has(f"all {N:,} records, an HSE06 band gap for {N-mg:,} ({100*(N-mg)/N:.1f}\\%)")
has(f"{b['<1.0'][0]:,} of {b['<1.0'][1]:,} ({100*b['<1.0'][0]/b['<1.0'][1]:.1f}\\%)"); has(f"Among the least dense records, {100*b['<1.0'][0]/b['<1.0'][1]:.1f}\\%")
has(f"the share is {100*b['>=2.0'][0]/b['>=2.0'][1]:.1f}\\%"); has(f"occur in {100*mg/N:.1f}\\% of the catalogue")
q = an["queries"]; du = [v["distinct_utilities"] for v in q.values()]
has(f"only {min(du)} to {max(du)} distinct values", 2); ed = sorted(100*v["eta_density"] for v in q.values())[-3:]
has(f"{ed[0]:.0f}--{ed[2]:.0f}\\% of its variance for three of five"); has(f"{ed[0]:.0f}\\% to {ed[2]:.0f}\\% of the utility variance")
assert min(v["eta_both"] for v in q.values()) >= .996; has("at least 99.6\\% for every query")
w = [v["weights"] for v in q.values()]; pc = lambda f: f"{100*min(map(f, w)):.0f}\\% {{}} {100*max(map(f, w)):.0f}\\%"
has(pc(lambda x: x["density"]+x["band_gap"]).format("and") ); has(pc(lambda x: x["stability"]).format("to")); has(pc(lambda x: x["semantic"]).format("to"))
tb = [v["ties_at_best"] for v in q.values()]; has(f"Between {min(tb)} and {max(tb)} materials share the highest value")
has(f"just below {q['q3_lightweight_storage']['ties_at_best']} fully observed records"); W = q["q3_lightweight_storage"]["weights"]; 
ov = 0.7285714285714285; rest = W["semantic"]*ov+W["density"]+W["stability"]
has(f"utility of {rest/(1-W['band_gap']):.3f}"); has(f"utility would be {rest+.5*W['band_gap']:.3f}")
# traces and shortlists
tr = [json.loads(x) for x in gzip.open(F("data/traces.jsonl.gz"), "rt")]; g = [r for r in tr if r["property"] == "band_gap"]; m = [r for r in g if r["raw_value"] is None]
has(f"{len(tr):,} trace records, seven for each of the {len(g):,} selections"); has(f"{len({r['run_id'] for r in tr})} rankings and {len(g):,} selections")
has(f"{len(m)} of the {len(g):,} selections ({100*len(m)/len(g):.1f}\\%)"); has(f"from the {len({r['qmof_id'] for r in m})} that were selected without one"); assert {r["query_id"] for r in m} == {"q3_lightweight_storage"}
c = Counter(r["method"] for r in m); has(f"{2*c['SemanticOnly']}\\% for ranking by semantic relevance alone, {2*c['Random']}\\% for random selection, {2*c['ParetoCrowding']}\\% for ParetoCrowding"); assert len(c) == 3
# fault injection and tolerance
k = fa["counts"]; full = {a: v for a, v in k.items() if "|full|" in a}; tot = sum(v["n"] for v in full.values()); assert all(v["n"] == v["as_designed"] for v in full.values())
has(f"{tot:,} claims"); has(f"from {fa['runs']} of the 700 runs"); has(f"all {full['Masked score called used|full|false']['n']} false statements")
at = lambda p, k, x: f"{100*p['at_rule'][x][k]:.1f}\\%"
D, B = to["density"], to["band_gap"]; has(f"({D['materials']} materials) and band gaps ({B['materials']} materials)"); has(f"({D['wrong_pairs']:,} density and {B['wrong_pairs']:,} band-gap pairs)")
has(f"only {at(D,'true_1','0.005')} of true densities and {at(B,'true_1','0.005')} of true band gaps"); has(f"{at(D,'true_2','0.005')} of densities")
has(f"from {at(D,'wrong_2','0.005')} to {at(D,'wrong_2','0.02')} for density and from {at(B,'wrong_2','0.005')} to {at(B,'wrong_2','0.02')} for band gap")
rr = lambda p, d: f"{100*p['rounding_rule'][d]['wrong']:.1f}\\%"
has(f"it accepted {rr(D,'2')} of the wrong densities and {rr(B,'2')} of the wrong band gaps"); has(f"{rr(D,'1')} and {rr(B,'1')} of wrong values")
# Table 3
R = [("Pilot","Rule-based","pilot_eval"),("Held-out","Hand-written","heldout_oracle_eval"),("Held-out","Rule-based","heldout_eval"),("Held-out","Llama 3.1 8B","heldout_llm_eval"),("Held-out","Llama 3.2 3B","heldout_llama3_2_3b_eval"),("Held-out","Qwen2.5 7B","heldout_qwen2_5_7b_eval")]
for s_, e, f in R:
    for cond, y in (("with_tracing","Yes"),("without_tracing","No")):
        M = J(f"evaluations/{f}.json")[cond]["metrics"]; a = M["accuracy"]
        has(f"{s_} & {e} & {y} & {round(40*a)}/40 & {a:.3f} & {M['macro_f1']:.3f} & {M['kappa']:.3f} & {M['false_supported']} & {M['unparsed']} \\\\")
# template explanations
t = J("evaluations/template_explanations.json"); has(f"yielded {t['claims']:,} claims"); [has(f"& {v['supported']:,} & {v['supported']:,} \\\\") for v in t["counts"]["with_tracing"].values()]
# four-condition experiment
C4 = ["C1_bare","C2_values","C3_provenance","C4_feedback"]
for f, key in (("exp","llama3.1"),("exp_qwen","qwen2.5")):
    rows = [json.loads(x) for x in (F(f"model_responses/{f}/explanations.jsonl")).open()]
    for cnd, lab in zip(C4, ("Bare","Values","Provenance","Feedback")):
        v = [[c["verdict"] for c in r["claims"]] for r in rows if r["condition"] == cnd]; z = Counter(sum(v, [])); tt = sum(z.values())
        has(f"{lab} & {tt} & {z['supported']} & {z['contradicted']} & {z['insufficient_evidence']} & {100*(tt-z['supported'])/tt:.1f}\\% & {sum(set(x)=={'supported'} for x in v)}/15")
    r = lambda x: f"{round(abs(x))}"
    e = cl[key]; d1, d2, d3 = (e[f"{a}-{b}|material"] for a, b in zip(C4[1:], C4))
    name = {"llama3.1":"Llama 3.1","qwen2.5":"Qwen2.5"}[key]; lo, hi = sorted(abs(x) for x in d1["ci95"])
    ci = '95\\% interval ' if key[0] == 'l' else ''
    has(f"{r(d1['difference'])} {'percentage points' if key[0]=='l' else 'points'} for {name} ({ci}{lo:.0f} to {hi:.0f}, {'exact ' if key[0]=='l' else ''}$p={d1['p_exact']:.3f}$)")
    sg = lambda x: ("-" if round(x) < 0 else "+")+str(abs(round(x)))
    has(f"${sg(d2['difference'])}$ point{'s' if abs(round(d2['difference']))>1 else ''} for {name} (${sg(d2['ci95'][0])}$ to ${sg(d2['ci95'][1])}$, $p={d2['p_exact']:.2f}$)")
    if key[0] == "l": has(f"by {r(d3['difference'])} points for {name} ({r(d3['ci95'][1])} to {r(d3['ci95'][0])})"); has(f"($p={d3['p_exact']:.2f}$)")
    else: has(f"${sg(d3['difference'])}$ points (${sg(d3['ci95'][0])}$ to ${sg(d3['ci95'][1])}$, $p={d3['p_exact']:.2f}$)")
# codings
st = Counter((r["writer"][0], r["condition"][:2], r["code"]) for r in csv.DictReader((F("code/audit/coding/stability_inference_pass2.csv")).open()))
has(f"in {st['l','C2','yes']} of 15 explanations with values, {st['l','C3','yes']} with provenance and {st['l','C4','yes']} after feedback, with another {st['l','C2','uncertain']}, {st['l','C3','uncertain']} and {st['l','C4','uncertain']} uncertain")
assert st['q','C2','yes'] == st['q','C3','yes'] == st['q','C4','yes']; has(f"in {st['q','C2','yes']} explanations in each of these conditions, with {st['q','C2','uncertain']} uncertain cases")
fr = Counter((r["code"], r["uncertain"]) for r in csv.DictReader((F("code/audit/coding/frame_comparison_llama3.1.csv")).open())); lost = fr["lost",""]+fr["lost","yes"]; mi = fr["minor",""]+fr["minor","yes"]
has(f"{fr['identical','']} of its 40 frames were identical and {mi} differed"); has(f"The other {lost}, including"); has(f"lies between {fr['lost','']} and {lost+fr['minor','yes']}")
M_ = cl["missing_gap"]; a = M_["misleading_row_vs_values_both"]; has(f"{a['a'][0]} of {a['a'][1]} explanations were misleading, {M_['misleading_row_vs_values_llama']['a'][0]} from Llama 3.1 and {M_['misleading_row_vs_values_qwen']['a'][0]} from Qwen2.5")
has(f"concern {a['materials_with_difference']} different materials"); has(f"involving {a['materials_with_difference']} of {a['materials']} materials"); has(f"by {a['difference_points']:.0f} percentage points (95\\% interval {a['ci95'][0]:.0f} to {a['ci95'][1]:.0f}; exact sign-flip test, $p<0.001$)"); assert a["p_sign_flip"] < .001
has(f"(9 against 0 of 30, $p={M_['misleading_row_vs_values_qwen']['p_sign_flip']:.3f}$)"); has(f"(5 against 0, $p={M_['misleading_row_vs_values_llama']['p_sign_flip']:.2f}$)"); has(f"no longer clear ($p={M_['misleading_row_vs_values_both_certain_only']['p_sign_flip']:.2f}$)")
dq = M_["disclosed_provenance_vs_values_qwen"]; has(f"from {dq['b'][0]} to {dq['a'][0]} is not statistically clear (exact sign-flip test, $p={dq['p_sign_flip']:.2f}$)")
x = cl["extraction"]; S, bt = x["status"], x["by_type"]; ns = x["statements"]
has(f"contain {ns} statements. The extractor captured {S['faithful']} of them ({x['recall'][0]:.0f}\\%, 95\\% interval {x['recall'][1][0]:.0f} to {x['recall'][1][1]:.0f}), altered {S['altered']}, found but could not parse {S['found but unparsed']}, and missed {S['missed']}")
has(f"Of the {x['claims']} claims it returned, {x['claim_codes']['faithful']} ({x['precision'][0]:.0f}\\%, {x['precision'][1][0]:.0f} to {x['precision'][1][1]:.0f})")
of = lambda t: f"{bt[t].get('faithful',0)} of {sum(bt[t].values())}"
has(f"({of('property value')})"); has(of("score")+" cases"); has(f"only {of('inference or suitability')} were captured"); has(f"only {of('inference or suitability')} inferences"); has(of("provenance or missing input")+" cases"); has(f"captured {x['recall'][0]:.0f}\\% of the statements")
has(f"{x['contradicted_not_faithful'][0]} of {x['contradicted_not_faithful'][1]} contradicted claims"); has(f"{x['supported_not_faithful'][0]} of {x['supported_not_faithful'][1]} supported claims")
# cost
z = {r["runs"]: r for r in sc}; has(f"took {z[1]['build_s']:.2f} s for one run and {z[300]['build_s']:.1f} s for 300 runs with {z[300]['triples']:,} triples"); has(f"at {z[1]['shacl_s']:.1f} s for one run and {z[30]['shacl_s']:.0f} s for 30 runs")
md = [r["verify_ms_median"] for r in sc]; has(f"between {min(md):.0f} and {max(md):.0f} ms"); has(f"rose from {z[1]['verify_ms_p95']:.0f} ms to {z[300]['verify_ms_p95']/1000:.0f} s")
print(f"{n} checks, {len(bad)} not found in the text"); [print("  ", b) for b in bad]; sys.exit(bool(bad))
