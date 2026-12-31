"""Prepare a checksummed, lossless public-corpus import from the Grainit reproduction.

No remote connection. The output is local-data/grainit/postgres-corpus.json.
"""
import hashlib
import json
import math
from pathlib import Path
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
evidence = json.loads((ROOT / "frontend/public/evidence.json").read_text())
folder = ROOT / "local-data/grainit"
source = evidence["source"]
raw = folder / (source["archive_sha256"] + ".zip")
if hashlib.sha256(raw.read_bytes()).hexdigest() != source["archive_sha256"]:
    raise ValueError("Original archive checksum mismatch")
if source["license"] != "CC BY 4.0" or source["doi"] != "10.5281/zenodo.15838272":
    raise ValueError("Dataset not qualified for this public import")
rows = pq.read_table(folder / "silver.parquet").to_pylist()
samples = {r["id"]: r for r in evidence["samples"]}
axis = evidence["axis"]
vectors = {r["sample_id"]: r["reflectance"] for r in rows}
if len(rows) != len(vectors) or len(evidence["samples"]) != len(samples) or vectors.keys() != samples.keys():
    raise ValueError("Missing or duplicate sample IDs")
for ident, y in vectors.items():
    if len(y) != len(axis) or not all(math.isfinite(v) for v in y):
        raise ValueError(f"Invalid vector: {ident}")
for example in evidence["spectra"]:
    if vectors[example["id"]] != example["y"]:
        raise ValueError("Public example and corpus do not match")
doc = {"source": source, "axis": axis, "files": evidence["files"], "samples": list(samples.values()),
       "spectra": [{"id": k, "y": v} for k, v in vectors.items()],
       "analytics": {k: v for k, v in evidence.items() if k not in ("source", "files", "samples", "axis", "spectra")},
       "examples": [v["id"] for v in evidence["spectra"]]}
doc["analytics"]["example_ids"] = doc["examples"]
out = folder / "postgres-corpus.json"
out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
print(f"Prepared {len(rows)} authentic spectra, {sum(map(len,vectors.values()))} points; SHA-256 {hashlib.sha256(out.read_bytes()).hexdigest()}")
