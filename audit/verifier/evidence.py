"""Evidence graphs for the verifier.

``build_evidence_graph`` joins three sources into one QMOF-Audit graph:

1. execution traces of the named runs (via ``audit/graph/build_graph.py``);
2. property observations from the QMOF metadata snapshot for materials that
   are not in those runs, built with the same rules as the trace graph;
3. a density computed from each material's relaxed CIF, as a separate
   observation derived from its own source (the CIF file, by SHA-256).

``strip_tracing`` produces the ablation graph: what the verifier would see
without dependency tracing, i.e. what QMOF-Rec's own ranking outputs already
expose (``rankings_all_topk.csv``): material records, values (a missing value
stays blank), the availability mask, per-run scores and ranks. It drops what
tracing adds: evidence type, source fields, transformations with their inputs,
missing inputs and fallbacks, used-in-ranking flags and stands-in-for notes.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Iterable

from rdflib import RDF, RDFS, BNode, Graph, Literal
from rdflib.namespace import XSD

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "audit" / "graph"))
from build_graph import (  # noqa: E402
    PROV, QA, QUDT, UNIT, UNITS, GraphBuilder, _iri, material_iri, observation_iri,
)

METADATA = ROOT / "backend" / "vector_db" / "metadata.json"
CIF_DIR = ROOT / "backend" / "data" / "relaxed_structures"
METADATA_PROPS = {"band_gap": "eV", "density": "g/cm3", "void_fraction": "dimensionless"}
AVOGADRO = 6.02214076e23


def finite(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(value) else value


def load_metadata(path: Path = METADATA) -> dict[str, dict]:
    return {r["qmof_id"]: r for r in json.loads(Path(path).read_text())}


def cif_density(path: Path) -> float:
    """Density in g/cm3 from a relaxed CIF: formula mass / cell volume."""
    from pymatgen.core import Composition

    text = path.read_text()
    volume = float(re.search(r"_cell_volume\s+([\d.]+)", text).group(1))
    formula = re.search(r"_chemical_formula_sum\s+'([^']+)'", text).group(1)
    return float(Composition(formula).weight) / AVOGADRO / (volume * 1e-24)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_evidence_graph(records: Iterable[dict], qmof_ids: Iterable[str], *,
                         metadata: dict[str, dict] | None = None,
                         metadata_path: Path = METADATA, cif_dir: Path = CIF_DIR) -> Graph:
    records = list(records)
    builder = GraphBuilder()
    for rec in sorted(records, key=lambda r: r["property"] not in METADATA_PROPS):
        builder.add(rec)
    g = builder.g

    metadata = metadata if metadata is not None else load_metadata(metadata_path)
    meta_sha = (records[0].get("metadata_sha256") if records else None) or _sha256(metadata_path)
    source = builder.source(meta_sha)
    for qid in sorted(set(qmof_ids)):
        row = metadata.get(qid)
        if row is None:
            continue
        builder.material(qid, row.get("formula"))
        for prop, unit in METADATA_PROPS.items():
            builder.observation({"qmof_id": qid, "property": prop, "raw_value": finite(row.get(prop)),
                                 "unit": unit, "evidence_type": "computed"}, source)
        cif = Path(cif_dir) / f"{qid}.cif"
        if cif.exists():
            add_cif_density(g, qid, cif)
    return g


def add_cif_density(g: Graph, qid: str, cif: Path) -> None:
    src = _iri("source", "cif", _sha256(cif))
    g.add((src, RDF.type, QA.Source))
    g.add((src, QA.sha256, Literal(_sha256(cif))))
    g.add((src, RDFS.label, Literal(f"relaxed CIF {cif.name}")))
    g.add((src, PROV.wasAttributedTo, QA["agent/qmof-database"]))
    obs = observation_iri(qid, "density_cif")
    g.add((obs, RDF.type, QA.PropertyObservation))
    g.add((obs, QA.ofMaterial, material_iri(qid)))
    g.add((obs, QA.propertyName, Literal("density_cif")))
    g.add((obs, QA.evidenceType, QA.Computed))
    g.add((obs, QA.availability, QA.Observed))
    g.add((obs, QA.sourceField, Literal("cif: formula mass / _cell_volume")))
    g.add((obs, PROV.wasDerivedFrom, src))
    value = BNode()
    g.add((obs, QA.hasValue, value))
    g.add((value, RDF.type, QUDT.QuantityValue))
    g.add((value, QUDT.numericValue, Literal(cif_density(cif), datatype=XSD.double)))
    g.add((value, QUDT.unit, UNITS["g/cm3"]))


TRACING_PREDICATES = {QA.evidenceType, QA.sourceField, QA.methodNote, QA.missingInput, QA.fallbackPolicy,
                      QA.standsInFor, QA.usedInRanking, QA.usedInDiversity}


def strip_tracing(g: Graph) -> Graph:
    """Ablation: the same records without dependency tracing (see module doc)."""
    out = Graph()
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns)
    transformations = set(g.subjects(RDF.type, QA.Transformation))
    for s, p, o in g:
        if p in TRACING_PREDICATES or s in transformations:
            continue
        if p == PROV.wasGeneratedBy and o in transformations:
            continue
        if p == PROV.used and (s, RDF.type, QA.RecommendationRun) in g:
            continue
        out.add((s, p, o))
    return out
