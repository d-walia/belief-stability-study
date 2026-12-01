#!/usr/bin/env python3
"""Turn the phone label page's saved records (one JSON per document, as ArtifactData saves
them) into data/human_labels.json for extract/agreement.py --human.

    python3 analysis/pull_labels.py <dir with the saved label docs>
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1]); out = {}
for f in sorted(src.rglob("*.json")):
    d = json.loads(f.read_text()); rec = d.get("data", d)
    if not rec.get("item_id"): continue
    out[rec["item_id"]] = {"brands": rec.get("brands", []), "warned": rec.get("warned", []), "picked": rec.get("picked")}
(ROOT / "data").mkdir(exist_ok=True)
(ROOT / "data" / "human_labels.json").write_text(json.dumps(out, indent=2))
print(f"{len(out)} human labels -> data/human_labels.json")
