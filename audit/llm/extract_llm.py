"""LLM claim extraction: free text -> verifier claim frames (JSON).

The model only translates sentences into frames; it never judges them. The
verdict always comes from the deterministic verifier, so a model mistake can
cost coverage or mis-state a claim, but cannot mark a false claim supported by
itself. Output is validated against the frame schema; anything invalid becomes
an ``unparsed`` frame and is answered with insufficient evidence.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verifier"))
from claims import ClaimFrame  # noqa: E402
from verify import SCORE_ONLY  # noqa: E402

PROMPT_VERSION = "extract_v1"
# Arguments and number of materials a rule cannot do without; a frame lacking them is unparsed, never guessed.
REQUIRED_ARGS = {"value": ("value",), "compare": ("op",), "extreme_in_run": ("extreme", "k"), "rank": ("rank",),
                 "in_window": ("lo", "hi"), "below": ("threshold",), "evidence_type": ("type",),
                 "prediction_exists": ("value",), "score_fallback": ("value",),
                 "proxy_input_replaced": ("proxy", "value"), "functional_conflict": ("f1", "f2")}
TWO_MATERIALS = {"compare", "record_conflict", "same_material"}
PROPS = ["band_gap", "density", "void_fraction", "stability", "semantic_relevance", "proxy_s", "proxy_a"]
KINDS = {
    "value": "a property has a stated value. args: value (number), unit ('eV','g/cm3','kg/m3'), approx (bool), "
             "qualifier ('calculated','measured' or null)",
    "compare": "two materials compared on one property; materials=[A,B]. args: op ('gt' if A is higher/wider/"
               "larger, 'lt' if lower/narrower/smaller), delta (number, 0 if no margin given)",
    "extreme_in_run": "a material is the lowest/highest of the top-k picks of a run. args: extreme ('min'|'max'), k",
    "rank": "a material was ranked at a position in a run. args: rank (int)",
    "in_window": "a property lies within a numeric range. args: lo, hi, value (number or null), unit",
    "below": "a property is below a threshold. args: threshold, unit",
    "evidence_type": "how a value or score was obtained. args: type ('Computed','Experimental','Predicted',"
                     "'HeuristicProxy'), target ('score' for scores/proxies, omit for property values), functional "
                     "('HSE06'|'PBE', optional), input (property a heuristic is derived from, optional), value, unit",
    "prediction_exists": "a model predicts a value. args: value, unit",
    "used_in_ranking": "a property or its score contributed to the ranking. args: value, unit (optional)",
    "used_observed": "the ranking used an observed (not missing) value of the property",
    "score_fallback": "a score was set to a default because the property was missing. args: value",
    "proxy_input_replaced": "a proxy replaced a missing input with a default. args: proxy ('proxy_s'|'proxy_a'), "
                            "value",
    "missing_not_ranked": "a property is unavailable and not used in ranking",
    "cif_agreement": "recorded density agrees (agree=true) or conflicts (agree=false) with the CIF. args: tol, agree",
    "record_conflict": "QMOF holds conflicting records for a formula; materials=[A,B]",
    "same_material": "two QMOF IDs are the same material; materials=[A,B]",
    "functional_conflict": "band gaps from two DFT functionals disagree. args: f1, f2",
    "cross_run_conflict": "a property value differs between runs",
    "application": "a performance, application, synthesis or stability claim. args: aspect (short snake_case, "
                   "e.g. 'co2_adsorption_performance','water_stability','porosity','photocatalytic_activity'); "
                   "set prop='void_fraction' only for porosity",
    "unparsed": "any other factual statement about a material",
}

SYSTEM = f"""You convert explanations of recommended metal-organic frameworks into atomic claims for a verifier.
Return JSON: {{"claims": [frame, ...]}}. One frame per atomic factual statement about a material; split
sentences that state several facts. Do not judge whether claims are true. Do not add claims that are not in the
text. Generic statements with no material-specific fact can be skipped.

Each frame: {{"kind": one of the kinds below, "materials": ["qmof-xxxxxxx", ...], "prop": one of {PROPS} or null,
"args": {{...}}, "text": the exact span of the explanation the claim comes from, "claim_type": "property" |
"computation" | "application"}}.

Kinds:
""" + "\n".join(f"- {k}: {v}" for k, v in KINDS.items())


def extract_llm(llm, text: str, context_run: str | None = None, default_material: str | None = None,
                ) -> list[ClaimFrame]:
    user = (f"Context: recommendation run {context_run or 'unknown'}"
            + (f"; the explanation is about {default_material}" if default_material else "")
            + f".\n\nEXPLANATION:\n{text}")
    raw = llm.complete([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], json_mode=True)
    try:
        items = json.loads(raw).get("claims", [])
    except (json.JSONDecodeError, AttributeError):
        return [ClaimFrame("unparsed", [default_material] if default_material else [], text=text, run=context_run)]
    frames = []
    for it in items if isinstance(items, list) else []:
        frames.append(validate(it, text, context_run, default_material))
    return frames


def _states_score(text: str, span: str, prop: str | None, args: dict) -> bool:
    """True if a "value" frame is about a ranking score (0-1, no unit), not about the material property itself."""
    if prop in SCORE_ONLY:
        return True
    if str(args.get("unit", "")).lower() not in ("", "score", "none", "unitless", "dimensionless"):
        return False
    sentence = next((s for s in re.split(r"(?<=[.!?])\s+", text) if span.strip(" .") in s), span)
    return re.search(r"score", sentence, re.I) is not None


def validate(it: dict, text: str, run: str | None, default_material: str | None) -> ClaimFrame:
    span = str(it.get("text") or text)
    mats = [m for m in (it.get("materials") or []) if isinstance(m, str) and re.fullmatch(r"qmof-[0-9a-f]{7}", m)]
    if not mats and default_material:
        mats = [default_material]
    kind = it.get("kind")
    prop = it.get("prop") if it.get("prop") in PROPS else None
    # null means "not given", so it is the same as leaving the argument out
    args = {k: v for k, v in it["args"].items() if v is not None} if isinstance(it.get("args"), dict) else {}
    ctype = it.get("claim_type") if it.get("claim_type") in ("property", "computation", "application") else "property"
    if kind not in KINDS or not mats:
        return ClaimFrame("unparsed", mats, text=span, run=run)
    for key in ("value", "lo", "hi", "delta", "threshold", "tol"):
        if key in args and args[key] is not None:
            try:
                args[key] = float(args[key])
            except (TypeError, ValueError):
                return ClaimFrame("unparsed", mats, text=span, run=run)
    for key in ("k", "rank"):
        if key in args:
            try:
                args[key] = int(args[key])
            except (TypeError, ValueError):
                return ClaimFrame("unparsed", mats, text=span, run=run)
    for key in ("unit", "aspect", "f1", "f2", "functional", "type"):
        if key in args and not isinstance(args[key], (list, dict)):
            args[key] = str(args[key])
    if any(isinstance(v, (list, dict)) for v in args.values()) \
            or any(key not in args for key in REQUIRED_ARGS.get(kind, ())) \
            or (kind in TWO_MATERIALS and len(mats) < 2):
        return ClaimFrame("unparsed", mats, text=span, run=run)
    if kind == "compare":
        args.setdefault("delta", 0.0)
        if args["op"] not in ("gt", "lt"):
            return ClaimFrame("unparsed", mats, text=span, run=run)
    if kind == "application":
        args.setdefault("aspect", "unspecified")
    if kind == "cif_agreement":
        args.setdefault("tol", 0.01)
        args["agree"] = bool(args.get("agree", True))
    needs_prop = {"value", "compare", "extreme_in_run", "in_window", "below", "evidence_type", "prediction_exists",
                  "used_in_ranking", "used_observed", "score_fallback", "proxy_input_replaced",
                  "missing_not_ranked", "cross_run_conflict"}
    if kind in needs_prop and prop is None:
        return ClaimFrame("unparsed", mats, text=span, run=run)
    if kind == "proxy_input_replaced" and args.get("proxy") not in ("proxy_s", "proxy_a"):
        return ClaimFrame("unparsed", mats, text=span, run=run)
    # the prompt has no kind for "its density score is 1.0", so the model reports it as a property value
    if kind == "value" and _states_score(text, span, prop, args):
        kind = "score_value"
    return ClaimFrame(kind, mats, prop, args, run=run, text=span, claim_type=ctype)
