"""Stage 3: merge similar requests into groups.

TF-IDF (words + 2-word phrases) over request + customer quote, then average-linkage
agglomerative clustering on cosine distance. The threshold was tuned on separate dev
datasets (seeds 7, 11), never on the main dataset. A high threshold was chosen on
purpose: wrongly merging two different asks hides demand, while an extra split is
easy for a PM to spot.
"""
from collections import Counter

from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

DISTANCE_THRESHOLD = 0.92
NGRAM_RANGE = (1, 2)


def cluster(rows):
    docs = [f"{r['request']} {r['customer_quote']}" for r in rows]
    X = TfidfVectorizer(stop_words="english", ngram_range=NGRAM_RANGE,
                        sublinear_tf=True).fit_transform(docs).toarray()
    return AgglomerativeClustering(n_clusters=None, distance_threshold=DISTANCE_THRESHOLD,
                                   metric="cosine", linkage="average").fit_predict(X)


def build_groups(rows, companies):
    """rows: normalized requests. companies: {name: company row}. Returns groups sorted by demand."""
    labels = cluster(rows)
    by_label = {}
    for r, lab in zip(rows, labels):
        by_label.setdefault(lab, []).append(r)

    groups = []
    for members in by_label.values():
        cos = sorted({m["company"] for m in members})
        quotes, seen = [], set()
        for m in sorted(members, key=lambda m: m["received_date"], reverse=True):
            q = m["customer_quote"]
            if q and q not in seen:
                seen.add(q)
                quotes.append(f"“{q}” — {m['requester']}, {m['company']}")
        src = Counter(m["source"] for m in members)
        nps = [m["nps_score"] for m in members if m["nps_score"] is not None]
        requesters = sorted({f"{m['requester']} ({m['company']})" for m in members})
        groups.append({
            "title": Counter(m["request"] for m in members).most_common(1)[0][0],
            "raw_ids": [m["raw_id"] for m in members],
            "n_requests": len(members),
            "n_customers": len(cos),
            "n_enterprise": sum(companies[c]["segment"] == "Enterprise" for c in cos),
            "companies": cos,
            "requesters": requesters,
            "sources": " · ".join(f"{k} {v}" for k, v in src.most_common()),
            "anecdotes": quotes[:3],
            "first_seen": min(m["received_date"] for m in members),
            "last_seen": max(m["received_date"] for m in members),
            "avg_nps": round(sum(nps) / len(nps), 1) if nps else None,
            "text": " ".join(f"{m['request']} {m['customer_quote']}" for m in members),
        })
    groups.sort(key=lambda g: (-g["n_customers"], -g["n_requests"], g["title"]))
    for i, g in enumerate(groups, 1):
        g["group_id"] = f"G{i:03d}"
    return groups
