"""Stage 6: mock Jira sync.

Stands in for a periodic Jira API pull. Deterministic per group key, so IDs are
stable across runs. Two sync snapshots (previous and current) let the tracker show
what changed since the last refresh. Groups with more customers are more likely to
have been picked up, as they would be in practice.
"""
import hashlib
import random
from datetime import date

CURRENT_Q, NEXT_Q = "Q4 2026", "Q1 2027"
NOT_PICKED = "Not picked up"
PREV_SYNC, LAST_SYNC = date(2026, 11, 24), date(2026, 12, 1)

# (quarter, weight, [(previous status, current status), ...])
PLANS = [
    (CURRENT_Q, 4, [("In Progress", "In Progress"), ("In Progress", "In Review"),
                    ("In Review", "Done"), ("To Do", "In Progress"), ("Done", "Done")]),
    (NEXT_Q, 4, [("To Do", "To Do"), ("Backlog", "To Do"), ("To Do", "In Progress")]),
    ("Q2 2027", 2, [("Backlog", "Backlog"), ("Backlog", "To Do")]),
    ("Backlog", 2, [("Backlog", "Backlog")]),
]


def _rng(key):
    return random.Random(int(hashlib.md5(key.encode()).hexdigest()[:8], 16))


def sync(group, pl_code):
    r = _rng(group.get("key", group["title"]))
    p_picked = min(0.95, 0.25 + 0.08 * group["n_customers"])
    if r.random() > p_picked:
        return {"jira_id": "", "status": "", "prev_status": "", "quarter": NOT_PICKED,
                "last_synced": None}
    quarter, _, transitions = r.choices(PLANS, weights=[p[1] for p in PLANS])[0]
    prev, cur = r.choice(transitions)
    return {"jira_id": f"{pl_code}-{r.randint(100, 999)}", "status": cur, "prev_status": prev,
            "quarter": quarter, "last_synced": LAST_SYNC}
