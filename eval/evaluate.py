"""Score grouping and classification against the hidden answer key.

Usage: python -m eval.evaluate            (main set + dev sets)
Writes output/eval_results.json for the workbook's Eval tab.
"""
import csv
import json
from collections import Counter
from pathlib import Path

from sklearn.metrics import adjusted_rand_score, homogeneity_completeness_v_measure

from signal_desk.pipeline import ROOT, run

PL_CODES = ["ADM", "RPT", "INT", "WFL", "MOB"]


def evaluate(data_dir, classifier="rules"):
    res = run(data_dir, classifier=classifier)
    with open(data_dir / "answer_key.csv", encoding="utf-8") as f:
        key = {r["raw_id"]: r for r in csv.DictReader(f)}
    norm, groups = res["normalized"], res["groups"]

    truth = [key[n["raw_id"]]["theme_id"] for n in norm]
    pred = [n["group_id"] for n in norm]
    h, c, _ = homogeneity_completeness_v_measure(truth, pred)

    # wrong merges: groups whose members come from more than one true theme
    impure = []
    for g in groups:
        themes = Counter(key[r]["theme_id"] for r in g["raw_ids"])
        if len(themes) > 1:
            impure.append({"group_id": g["group_id"], "title": g["title"], "themes": dict(themes)})
    # splits: true themes spread across more than one group
    theme_groups = {}
    for n in norm:
        theme_groups.setdefault(key[n["raw_id"]]["theme_id"], set()).add(n["group_id"])
    splits = {t: sorted(gs) for t, gs in theme_groups.items() if len(gs) > 1}

    # classification at group level (true PL = majority PL of members)
    confusion = {t: {p: 0 for p in PL_CODES} for t in PL_CODES}
    correct, misses, low_conf = 0, [], 0
    for g in groups:
        true_pl = Counter(key[r]["product_line_code"] for r in g["raw_ids"]).most_common(1)[0][0]
        p = g["classification"]["code"]
        confusion[true_pl][p] += 1
        if p == true_pl:
            correct += 1
        else:
            misses.append({"group_id": g["group_id"], "title": g["title"], "true": true_pl,
                           "predicted": p, "confidence": g["classification"]["confidence"]})
        low_conf += g["classification"]["confidence"] < 0.6
    req_correct = sum(
        next(g for g in groups if g["group_id"] == n["group_id"])["classification"]["code"]
        == key[n["raw_id"]]["product_line_code"] for n in norm)

    return {
        "requests": len(norm), "true_themes": len(set(truth)), "groups": len(groups),
        "ari": round(adjusted_rand_score(truth, pred), 3),
        "homogeneity": round(h, 3), "completeness": round(c, 3),
        "wrong_merges": impure, "split_themes": splits,
        "class_accuracy_groups": round(correct / len(groups), 3),
        "class_accuracy_requests": round(req_correct / len(norm), 3),
        "low_confidence_groups": low_conf,
        "misclassified": misses, "confusion": confusion,
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Score the pipeline against the answer key.")
    ap.add_argument("--classifier", choices=["rules", "llm"], default="rules")
    clf = ap.parse_args().classifier
    out = {"main": evaluate(ROOT / "data", clf)}
    for d in sorted((ROOT / "data").glob("dev_seed*")):
        out[d.name] = evaluate(d, clf)
    for name, r in out.items():
        print(f"{name:12s} groups {r['groups']}/{r['true_themes']}  ARI {r['ari']}  "
              f"homog {r['homogeneity']}  compl {r['completeness']}  "
              f"wrong merges {len(r['wrong_merges'])}  splits {len(r['split_themes'])}  "
              f"class acc (groups) {r['class_accuracy_groups']}  (requests) {r['class_accuracy_requests']}")
    for m in out["main"]["misclassified"]:
        print("  MISS", m)
    name = "eval_results.json" if clf == "rules" else f"eval_results_{clf}.json"
    (ROOT / "output" / name).write_text(json.dumps(out, indent=1))
