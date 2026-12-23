#!/usr/bin/env python3
"""Agreement, adjudication and the updated Table 3, from returned annotation workbooks.

    # 1. agreement between two independent annotators, and an adjudication sheet with every disagreement
    python3 audit/annotation/analyse.py agreement A.xlsx B.xlsx --task claims --key claims_key.csv --write-adjudication adj.csv
    # 2. fill the column "final" of adj.csv in a meeting or with a third person, then
    python3 audit/annotation/analyse.py table3 A.xlsx B.xlsx --key claims_key.csv --adjudication adj.csv --evals DIR

The script never fills in a label. It stops if a verdict is missing, unless --partial is given, and
table3 stops while any disagreement has no final verdict.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

AUDIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AUDIT / "pilot"))
from agreement import cohen_kappa  # noqa: E402

TASKS = {"claims": ("Claims", "verdict", ("supported", "contradicted", "insufficient_evidence")),
         "missing_gap": ("Missing band gap", "code", ("misleading", "discloses", "silent")),
         "stability": ("Stability", "code", ("yes", "no", "uncertain")),
         "frames": ("Claim frames", "code", ("same meaning", "minor difference", "meaning changed or lost")),
         "extracted": ("Extracted claims", "code", ("faithful", "altered", "invented", "not a claim", "duplicate", "unparsed"))}
ROWS = [("Pilot", "Rule-based", "pilot", "pilot_eval.json"), ("Held-out", "Hand-written", "heldout", "heldout_oracle_eval.json"),
        ("Held-out", "Rule-based", "heldout", "heldout_eval.json"), ("Held-out", "Llama 3.1 8B", "heldout", "heldout_llm_eval.json"),
        ("Held-out", "Llama 3.2 3B", "heldout", "heldout_llama3_2_3b_eval.json"), ("Held-out", "Qwen2.5 7B", "heldout", "heldout_qwen2_5_7b_eval.json")]


def read(path: Path, task: str) -> dict[str, str | None]:
    title, col, allowed = TASKS[task]
    rows = load_workbook(path, read_only=True)[title].iter_rows(values_only=True)
    head = list(next(rows))
    out = {}
    for r in rows:
        if r[0] is None:
            continue
        v = r[head.index(col)]
        v = v.strip().lower() if isinstance(v, str) and v.strip() else None
        if v is not None and v not in allowed:
            raise SystemExit(f"{path.name}, {r[0]}: unknown value {v!r}; allowed: {allowed}")
        out[r[0]] = v
    return out


def pair(a: Path, b: Path, task: str, partial: bool) -> list[tuple[str, str, str]]:
    x, y = read(a, task), read(b, task)
    if set(x) != set(y):
        raise SystemExit("the two files do not contain the same items")
    for name, d in ((a.name, x), (b.name, y)):
        empty = [k for k, v in d.items() if v is None]
        if empty and not partial:
            raise SystemExit(f"{name}: {len(empty)} of {len(d)} items have no value yet, for example {sorted(empty)[:3]}")
    return [(k, x[k], y[k]) for k in sorted(x) if x[k] and y[k]]


def kappa_ci(p, n=10000, seed=0):
    rng, v = random.Random(seed), []
    for _ in range(n):
        s = [rng.choice(p) for _ in p]
        v.append(cohen_kappa([i[1] for i in s], [i[2] for i in s]))
    v.sort()
    return v[int(.025 * n)], v[int(.975 * n) - 1]


def report(name, p):
    a, b = [i[1] for i in p], [i[2] for i in p]
    lo, hi = kappa_ci(p)
    print(f"{name}: n={len(p)}, agreement {sum(x == y for x, y in zip(a, b))}/{len(p)}, kappa {cohen_kappa(a, b):.3f} (95% bootstrap {lo:.3f} to {hi:.3f})")


def scores(ref: list[str], got: list[str]) -> dict:
    labels = TASKS["claims"][2]
    f1 = []
    for lab in labels:
        tp = sum(r == g == lab for r, g in zip(ref, got))
        n = sum(r == lab for r in ref) + sum(g == lab for g in got)
        f1.append(2 * tp / n if n else 0.0)
    return {"correct": sum(r == g for r, g in zip(ref, got)), "n": len(ref), "macro_f1": sum(f1) / 3, "kappa": cohen_kappa(ref, got),
            "wrongly_supported": sum(g == "supported" != r for r, g in zip(ref, got))}


def table3(final: dict[tuple[str, str], str], evals: Path) -> list[dict]:
    """Recompute every row of Table 3 from stored verdicts and the given reference labels."""
    out = []
    for claim_set, extraction, tag, name in ROWS:
        path = next((p for p in (evals / name, AUDIT / "results" / name) if p.exists()), None)
        if path is None:
            raise SystemExit(f"{name} not found in {evals} or audit/results")
        d = json.loads(path.read_text(encoding="utf-8"))
        for cond, yes in (("with_tracing", "Yes"), ("without_tracing", "No")):
            cases = d[cond]["cases"]
            s = scores([final[tag, c["case_id"]] for c in cases], [c["verdict"] for c in cases])
            out.append({"set": claim_set, "extraction": extraction, "tracing": yes, **s,
                        "unparsed": sum(c["frame"] == "unparsed" for c in cases)})
    return out


def latex(rows) -> str:
    return "\n".join(f"{r['set']} & {r['extraction']} & {r['tracing']} & {r['correct']}/{r['n']} & {r['correct'] / r['n']:.3f} & "
                     f"{r['macro_f1']:.3f} & {r['kappa']:.3f} & {r['wrongly_supported']} & {r['unparsed']} \\\\" for r in rows)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("command", choices=("agreement", "table3"))
    p.add_argument("a", type=Path)
    p.add_argument("b", type=Path)
    p.add_argument("--task", choices=TASKS, default="claims")
    p.add_argument("--key", type=Path)
    p.add_argument("--write-adjudication", type=Path)
    p.add_argument("--adjudication", type=Path)
    p.add_argument("--evals", type=Path, default=AUDIT / "results")
    p.add_argument("--partial", action="store_true")
    a = p.parse_args(argv)
    pairs = pair(a.a, a.b, a.task if a.command == "agreement" else "claims", a.partial and a.command == "agreement")
    key = {r[next(iter(r))]: r for r in csv.DictReader(a.key.open(encoding="utf-8"))} if a.key else {}
    if a.command == "agreement":
        if not pairs:
            raise SystemExit("no item has been labelled by both annotators")
        report("Both annotators", pairs)
        if a.task == "claims" and key:
            for s in ("pilot", "heldout"):
                sub = [i for i in pairs if key[i[0]]["set"] == s]
                if sub:
                    report(f"  {s}", sub)
            for n, name in ((1, "annotator A"), (2, "annotator B")):
                report(f"  {name} against draft labels", [(i[0], i[n], key[i[0]]["draft_label"]) for i in pairs])
        print("confusion (A, B):", dict(Counter((x, y) for _, x, y in pairs if x != y)))
        if a.write_adjudication:
            with a.write_adjudication.open("w", newline="", encoding="utf-8") as h:
                w = csv.writer(h)
                w.writerow(["item_id", "annotator_a", "annotator_b", "final", "reason"])
                w.writerows([k, x, y, "", ""] for k, x, y in pairs if x != y)
        return 0
    if not key or not a.adjudication:
        raise SystemExit("table3 needs --key and --adjudication")
    adj = {r["item_id"]: r["final"].strip().lower() for r in csv.DictReader(a.adjudication.open(encoding="utf-8"))}
    final = {}
    for k, x, y in pairs:
        v = x if x == y else adj.get(k)
        if v not in TASKS["claims"][2]:
            raise SystemExit(f"{k}: annotators disagree and no valid final verdict is given")
        final[key[k]["set"], key[k]["case_id"]] = v
    report("Final agreement before adjudication", pairs)
    print(latex(table3(final, a.evals)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
