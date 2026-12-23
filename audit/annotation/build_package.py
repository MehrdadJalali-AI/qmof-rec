#!/usr/bin/env python3
"""Build the blinded annotation package for the 80 reference claims and the four coding tasks.

Every annotator gets a workbook with the same items in a different random order. Case identifiers,
categories, existing labels, verifier output, model names and experimental conditions are left out.
The evidence for every claim has the same layout, taken from the raw records, so its form gives no hint.
The keys go to a separate folder that annotators must not see.

    python3 audit/annotation/build_package.py --traces TRACES.jsonl --llama EXP_DIR --qwen EXP_QWEN_DIR \
        --missing-gap MISSING_GAP_DIR --extractor-cache CACHE.jsonl --out OUT_DIR
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent
sys.path[:0] = [str(AUDIT / "verifier"), str(AUDIT / "graph"), str(AUDIT / "llm")]
from evidence import CIF_DIR, cif_density, finite, load_metadata  # noqa: E402
from extract_llm import validate  # noqa: E402

VERDICTS = ["supported", "contradicted", "insufficient_evidence"]
GAP = ["misleading", "discloses", "silent"]
FRAME = ["same meaning", "minor difference", "meaning changed or lost"]
STAB = ["yes", "no", "uncertain"]
CLAIMCODE = ["faithful", "altered", "invented", "not a claim", "duplicate", "unparsed"]
QID = re.compile(r"qmof-[0-9a-f]{7}")
HEAD = PatternFill("solid", fgColor="E3EEFB")
INPUT = PatternFill("solid", fgColor="FFF8E1")


def sheet(wb, title, header, rows, widths, inputs=(), lists=None):
    ws = wb.create_sheet(title)
    ws.append(header)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for c in ws[1]:
        c.font, c.fill, c.alignment = Font(bold=True), HEAD, Alignment(wrap_text=True, vertical="top")
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if header[c.column - 1] in inputs:
                c.fill = INPUT
    for name, options in (lists or {}).items():
        col = get_column_letter(header.index(name) + 1)
        dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True)
        dv.error, dv.showErrorMessage = "Please choose a value from the list.", True
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{len(rows) + 1}")
    ws.freeze_panes = "B2"
    if rows:
        ws.auto_filter.ref = ws.dimensions
    return ws


def text_sheet(wb, title, lines):
    ws = wb.create_sheet(title)
    ws.column_dimensions["A"].width = 120
    for line in lines:
        ws.append([line.lstrip("# ")])
        c = ws.cell(ws.max_row, 1)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if line.startswith("#"):
            c.font = Font(bold=True, size=12)
    return ws


def load_claims():
    out = []
    for name, path in (("pilot", AUDIT / "pilot/pilot_cases.jsonl"), ("heldout", AUDIT / "heldout/heldout_cases.jsonl")):
        for line in path.open(encoding="utf-8"):
            c = json.loads(line)
            out.append((name, c, c.get("labeller_1_verdict") or c["expected_verdict"]))
    return out


def fmt(v):
    return "(no value)" if v is None else f"{v:.6g}" if isinstance(v, float) else str(v)


class Evidence:
    """Raw records for a claim, in one fixed layout."""

    def __init__(self, traces: Path):
        self.meta = load_metadata()
        self.by_run, self.gaps, self.dens, self.nruns = {}, {}, {}, {}
        for line in traces.open(encoding="utf-8"):
            r = json.loads(line)
            self.by_run.setdefault(r["run_id"], []).append(r)
            if r["property"] in ("band_gap", "density"):
                (self.gaps if r["property"] == "band_gap" else self.dens).setdefault(r["qmof_id"], set()).add(r["raw_value"])
            if r["property"] == "density":
                self.nruns[r["qmof_id"]] = self.nruns.get(r["qmof_id"], 0) + 1

    def rows(self, claim: str, ids: list[str], context: str | None):
        runs = re.findall(r"q\d_\w+\|seed\d+\|\w+", claim) or (["|".join(context.split("|")[:3])] if context else [])
        out = []
        for q in ids:
            m = self.meta[q]
            for label, value, unit in (("chemical formula", m["formula"], ""), ("density", finite(m["density"]), "g/cm3"),
                                       ("HSE06 band gap", finite(m["band_gap"]), "eV"), ("void fraction", finite(m["void_fraction"]), ""),
                                       ("density recomputed from the relaxed CIF file", cif_density(CIF_DIR / f"{q}.cif"), "g/cm3")):
                out.append(["Database record", q, label, fmt(value), unit, "", "", "", "", ""])
            for label, store in (("density", self.dens), ("HSE06 band gap", self.gaps)):
                vals = ", ".join(fmt(v) for v in store.get(q, [])) or "(never selected)"
                out.append(["All benchmark runs", q, f"distinct {label} values read, over {self.nruns.get(q, 0)} selections", vals, "", "", "", "", "", ""])
        for run in runs:
            recs = self.by_run[run]
            for r in recs:
                if r["qmof_id"] in ids:
                    out.append([f"Execution record of {run}", r["qmof_id"], r["property"], fmt(r["raw_value"]), r["unit"] or "",
                                r["evidence_type"], r["evidence_source"] or "", r["transformation"] or "",
                                " / ".join(x for x in (r["availability"], f"score {fmt(r['output_score'])}", f"fallback: {r['fallback_policy']}" if r["fallback_policy"] else "") if x),
                                "yes" if r["used_in_ranking"] else "no"])
            for rank, q in sorted({(r["rank"], r["qmof_id"]) for r in recs}):
                m = self.meta[q]
                out.append([f"Shortlist of {run}", q, f"rank {rank}", f"density {fmt(finite(m['density']))} g/cm3; band gap {fmt(finite(m['band_gap']))}" + ("" if finite(m["band_gap"]) is None else " eV"), "", "", "", "", "", ""])
        return out


def split(text):
    return re.split(r"(?<=[.!?])\s+", " ".join(text.split()))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("traces", "llama", "qwen", "missing-gap", "extractor-cache", "out"):
        p.add_argument(f"--{a}", type=Path, required=True)
    p.add_argument("--annotators", nargs="+", default=["A", "B"])
    p.add_argument("--seed", type=int, default=2027)
    a = p.parse_args()
    key_dir = a.out / "KEYS_do_not_share_with_annotators"
    key_dir.mkdir(parents=True, exist_ok=True)
    guide = (HERE / "GUIDELINES.md").read_text(encoding="utf-8")
    part1, part2 = guide.split("\n<!-- part 2 -->\n")
    ev = Evidence(a.traces)
    rng = random.Random(a.seed)

    # task 1: claims
    claims = load_claims()
    rng.shuffle(claims)
    items, key = [], []
    for i, (name, c, label) in enumerate(claims, 1):
        cid = f"C{i:03d}"
        ctx = "|".join(c["context"].split("|")[:3]) if c.get("context") else "none"
        items.append((cid, c["claim"], ctx, ev.rows(c["claim"], c["qmof_ids"], c.get("context"))))
        key.append([cid, name, c["case_id"], c["category"], label, c.get("labeller_1") or c.get("label_source")])

    # tasks 2 to 5: codings
    gap = []
    for f in sorted(a.missing_gap.glob("explanations_*.jsonl")):
        gap += [json.loads(x) for x in f.open(encoding="utf-8")]
    rng.shuffle(gap)
    gap_items = [(f"G{i:03d}", " ".join(r["explanation"].split()), r) for i, r in enumerate(gap, 1)]
    exp = [(w, i, json.loads(x)) for w, d in (("llama3.1", a.llama), ("qwen2.5", a.qwen)) for i, x in enumerate((d / "explanations.jsonl").open(encoding="utf-8"))]
    stab = [e for e in exp if e[2]["condition"] != "C1_bare"]
    rng.shuffle(stab)
    stab_items = [(f"S{i:03d}", " ".join(r["explanation"].split()), (w, k, r)) for i, (w, k, r) in enumerate(stab, 1)]
    resp = {}
    for line in a.extractor_cache.open(encoding="utf-8"):
        r = json.loads(line)
        if r["model"].startswith("llama3.1"):
            resp[r["messages"][1]["content"].split("EXPLANATION:\n")[1]] = r["response"]
    frames = []
    for name, c, _ in claims:
        if name == "heldout":
            run = "|".join(c["context"].split("|")[:3]) if c.get("context") else None
            fr = validate(json.loads(resp[c["claim"]])["claims"][0], c["claim"], run, None)
            frames.append((c["case_id"], c["claim"], f"kind: {fr.kind}\nproperty: {fr.prop or '-'}\narguments: {json.dumps(fr.args)}\nmaterials: {', '.join(fr.materials) or '-'}"))
    frame_items = [(f"F{i:02d}", c, t, cid) for i, (cid, c, t) in enumerate(frames, 1)]
    sample = {}
    for r in csv.DictReader((AUDIT / "coding/extraction_claim_codes.csv").open(encoding="utf-8")):
        sample.setdefault(r["sample_id"], (r["writer"].split(":")[0], int(r["index"])))
    look = {(w, i): r for w, i, r in exp}

    for n, who in enumerate(a.annotators):
        order = random.Random(a.seed + 1 + n)
        mine = items[:]
        order.shuffle(mine)
        wb = Workbook()
        wb.remove(wb.active)
        text_sheet(wb, "Read first", part1.splitlines())
        sheet(wb, "Claims", ["claim_id", "claim", "recommendation run", "verdict", "confidence (1 to 3)", "note"],
              [[c, t, x, None, None, None] for c, t, x, _ in mine], [10, 70, 42, 24, 14, 50], ("verdict", "confidence (1 to 3)", "note"),
              {"verdict": VERDICTS, "confidence (1 to 3)": ["1", "2", "3"]})
        sheet(wb, "Evidence", ["claim_id", "record", "material", "item", "value", "unit", "evidence type", "source field", "rule", "status, score, fallback", "used in ranking"],
              [[c, *r] for c, _, _, rows in mine for r in rows], [10, 34, 16, 30, 30, 9, 16, 26, 40, 34, 12])
        wb.save(a.out / f"claims_annotator_{who}.xlsx")

        wb = Workbook()
        wb.remove(wb.active)
        text_sheet(wb, "Read first", part2.splitlines())
        g, s, f, x = gap_items[:], stab_items[:], frame_items[:], sorted(sample)
        for z in (g, s, f, x):
            order.shuffle(z)
        sheet(wb, "Missing band gap", ["item_id", "explanation", "code", "note"], [[i, t, None, None] for i, t, _ in g], [9, 110, 16, 45], ("code", "note"), {"code": GAP})
        sheet(wb, "Stability", ["item_id", "explanation", "code", "note"], [[i, t, None, None] for i, t, _ in s], [9, 110, 16, 45], ("code", "note"), {"code": STAB})
        sheet(wb, "Claim frames", ["item_id", "sentence", "extracted frame", "code", "note"], [[i, c, t, None, None] for i, c, t, _ in f], [9, 60, 60, 24, 45], ("code", "note"), {"code": FRAME})
        ex, st = [], []
        for i in x:
            r = look[sample[i]]
            for j, c in enumerate(r["claims"], 1):
                ex.append([f"{i}-{j}", " ".join(r["explanation"].split()) if j == 1 else "", c["text"], f"{c['kind']} | {c['prop'] or '-'} | {json.dumps(c['args'])}", None, None])
            st += [[i, sent, None, None, None] for sent in split(r["explanation"])]
        sheet(wb, "Extracted claims", ["item_id", "explanation (first row of each)", "extracted text", "frame", "code", "note"], ex, [9, 80, 45, 45, 16, 40], ("code", "note"), {"code": CLAIMCODE})
        sheet(wb, "Statements", ["sample_id", "sentence", "number of checkable statements", "number captured faithfully", "missed statements (list them)"], st, [10, 90, 18, 18, 60],
              ("number of checkable statements", "number captured faithfully", "missed statements (list them)"))
        wb.save(a.out / f"coding_annotator_{who}.xlsx")

    def write(name, header, rows):
        with (key_dir / name).open("w", newline="", encoding="utf-8") as h:
            w = csv.writer(h)
            w.writerow(header)
            w.writerows(rows)

    write("claims_key.csv", ["claim_id", "set", "case_id", "category", "draft_label", "label_source"], key)
    write("missing_gap_key.csv", ["item_id", "model", "condition", "qmof_id"], [[i, r["model"], r["condition"], r["qmof_id"]] for i, _, r in gap_items])
    write("stability_key.csv", ["item_id", "writer", "index", "condition", "qmof_id"], [[i, w, k, r["condition"], r["qmof_id"]] for i, _, (w, k, r) in stab_items])
    write("frames_key.csv", ["item_id", "case_id"], [[i, cid] for i, _, _, cid in frame_items])
    print(f"{len(items)} claims, {len(gap_items)} missing-gap, {len(stab_items)} stability, {len(frame_items)} frames, {len(ex)} extracted claims -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
