"""Run stages 2-6 end to end and write output/pipeline_results.json."""
import csv
import json
from datetime import date
from pathlib import Path

from .classify import classify
from .group import build_groups
from .jira_mock import sync
from .normalize import normalize

ROOT = Path(__file__).resolve().parent.parent


def load(data_dir):
    def rd(name):
        with open(data_dir / name, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    return rd


def run(data_dir=ROOT / "data"):
    rd = load(data_dir)
    shared = load(ROOT / "data")
    raw = rd("raw_requests.csv")
    companies = {c["company"]: c for c in rd("companies.csv")}
    product_lines = shared("product_lines.csv")

    normalized = [{**r, **normalize(r)} for r in raw]                         # stage 2
    groups = build_groups(normalized, companies)                              # stage 3
    gid_of = {rid: g["group_id"] for g in groups for rid in g["raw_ids"]}
    for n in normalized:
        n["group_id"] = gid_of[n["raw_id"]]
    for g in groups:
        g["classification"] = classify(g["text"])                             # stage 4
        g["jira"] = sync(g, g["classification"]["code"] or "GEN")             # stage 6 (5 = routing, done in the sheet)
    return {"normalized": normalized, "groups": groups, "product_lines": product_lines,
            "pm_roster": shared("pm_roster.csv"), "companies": list(companies.values()),
            "raw": raw}


def _json(o):
    return o.isoformat() if isinstance(o, date) else str(o)


if __name__ == "__main__":
    res = run()
    out = ROOT / "output" / "pipeline_results.json"
    out.parent.mkdir(exist_ok=True)
    slim = {k: res[k] for k in ("normalized", "groups")}
    out.write_text(json.dumps(slim, indent=1, default=_json))
    print(f"{len(res['normalized'])} requests -> {len(res['groups'])} groups -> {out}")
