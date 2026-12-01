"""Score Signal Desk on a hand-labelled sample of real (anonymized) feedback.

Usage:
    python -m eval.score_real eval/real_sample/my_sample.csv [--classifier rules|llm]

The CSV follows eval/real_sample/template.csv. Real records don't follow the synthetic
formats, so stage 2 keeps the full text (or uses the LLM extractor with --classifier llm).
Reports grouping quality, product-line accuracy and, when a second rater labelled the
product line, how often the two humans agree (Cohen's kappa) — the ceiling the model can
reasonably be expected to reach.
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from sklearn.metrics import adjusted_rand_score, cohen_kappa_score, homogeneity_completeness_v_measure

from signal_desk.classify import classify
from signal_desk.group import build_groups
from signal_desk.normalize import normalize
from signal_desk.pipeline import ROOT

REQUIRED = ["raw_id", "source", "received_date", "company", "requester", "raw_text",
            "true_theme", "true_product_line"]


def load(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    missing = [c for c in REQUIRED if c not in (rows[0] if rows else {})]
    if missing:
        raise SystemExit(f"Missing columns: {', '.join(missing)} (see eval/real_sample/template.csv)")
    return rows


def score(rows, classifier="rules", client=None):
    product_lines = list(csv.DictReader(open(ROOT / "data" / "product_lines.csv", encoding="utf-8")))
    if classifier == "llm" and client is None:
        from signal_desk.llm import ChatClient
        client = ChatClient()
    norm = []
    for r in rows:
        n = normalize(r)
        if n["context"] == "PARSE_FALLBACK" and client is not None:
            from signal_desk.llm import extract_llm
            n = extract_llm(r, client) or n
        norm.append({**r, **n})
    groups = build_groups(norm, {})
    gid = {rid: g["group_id"] for g in groups for rid in g["raw_ids"]}
    truth = [r["true_theme"] for r in rows]
    pred = [gid[r["raw_id"]] for r in rows]
    h, c, _ = homogeneity_completeness_v_measure(truth, pred)

    correct = 0
    for g in groups:
        if classifier == "llm":
            from signal_desk.llm import classify_llm
            code = classify_llm(g["text"], product_lines, client)["code"]
        else:
            code = classify(g["text"])["code"]
        for rid in g["raw_ids"]:
            true_pl = next(r["true_product_line"] for r in rows if r["raw_id"] == rid)
            correct += code == true_pl.strip().upper()

    out = {"records": len(rows), "true_themes": len(set(truth)), "groups": len(groups),
           "ari": round(adjusted_rand_score(truth, pred), 3), "homogeneity": round(h, 3),
           "completeness": round(c, 3), "product_line_accuracy": round(correct / len(rows), 3),
           "parse_fallbacks": sum(n["context"] == "PARSE_FALLBACK" for n in norm),
           "classifier": classifier}
    pairs = [(r["true_product_line"], r.get("second_rater_product_line")) for r in rows
             if r.get("second_rater_product_line")]
    if len(pairs) >= 10:
        a, b = zip(*pairs)
        out["human_agreement_kappa"] = round(cohen_kappa_score(a, b), 3)
        out["human_agreement_pct"] = round(sum(x == y for x, y in pairs) / len(pairs), 3)
    out["sources"] = dict(Counter(r["source"] for r in rows))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv")
    ap.add_argument("--classifier", choices=["rules", "llm"], default="rules")
    args = ap.parse_args()
    result = score(load(args.csv), args.classifier)
    print(json.dumps(result, indent=1))
    Path(ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "output" / f"real_eval_{Path(args.csv).stem}_{args.classifier}.json").write_text(json.dumps(result, indent=1))
