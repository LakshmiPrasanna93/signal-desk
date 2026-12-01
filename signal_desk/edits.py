"""Keep PM edits when the pipeline re-runs, and log every edit.

Each run rebuilds the workbook. Before it does, this module reads the PM-editable
(yellow) columns from the previous workbook and carries them onto the new groups.
Groups are matched by the raw requests they contain (Jaccard overlap >= 0.5), so an
edit survives even if group IDs shift because new requests arrived.

The Edit Log tab records each edit the first time a run sees it, and flags edits whose
group no longer exists so a PM can re-apply them. Excel does not record who typed a
value; use the file's version history for that.
"""
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

MATCH_THRESHOLD = 0.5
# (sheet, header) for each group-level PM field
GROUP_FIELDS = {
    "pl_override": ("4_Classified", "Product Line Override"),
    "reassign": ("5_Routed", "Reassign To"),
    "jira_id": ("6_Jira Tracking", "Jira ID"),
    "notes_grouped": ("3_Grouped", "PM Notes"),
    "notes_classified": ("4_Classified", "PM Notes"),
    "notes_routed": ("5_Routed", "PM Notes"),
    "notes_jira": ("6_Jira Tracking", "PM Notes"),
}
FIELD_LABEL = {
    "pl_override": "Product line override", "reassign": "Reassigned to", "jira_id": "Jira ID",
    "notes_grouped": "Note (3_Grouped)", "notes_classified": "Note (4_Classified)",
    "notes_routed": "Note (5_Routed)", "notes_jira": "Note (6_Jira Tracking)",
    "notes_raw": "Note (2_Normalized)",
}
LOG_HEADERS = ["Logged On", "Group ID", "Request", "Field", "From", "To", "Status"]


def _table(ws):
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    hdr = rows[0]
    return [dict(zip(hdr, r)) for r in rows[1:] if any(v is not None for v in r)]


def read_previous(path):
    """Return the previous workbook's PM edits, group membership and edit log (or None)."""
    path = Path(path)
    if not path.exists():
        return None
    wb = load_workbook(path)  # formulas as strings; we only read plain values
    prev = {"groups": {}, "members": {}, "raw_notes": {}, "titles": {}, "log": []}
    for r in _table(wb["2_Normalized"]):
        prev["members"].setdefault(r["Group ID"], set()).add(r["Raw ID"])
        if r.get("PM Notes"):
            prev["raw_notes"][r["Raw ID"]] = r["PM Notes"]
    for field, (sheet, header) in GROUP_FIELDS.items():
        if sheet not in wb.sheetnames:
            continue
        for r in _table(wb[sheet]):
            gid, v = r.get("Group ID"), r.get(header)
            prev["titles"][gid] = r.get("Request")
            if v not in (None, ""):
                prev["groups"].setdefault(gid, {})[field] = v
    if "Edit Log" in wb.sheetnames:
        prev["log"] = [r for r in _table(wb["Edit Log"]) if r.get("Field")]
    return prev


def match_groups(prev_members, groups):
    """Map each new group_id to the previous group_id with the most overlap."""
    mapping = {}
    for g in groups:
        new = set(g["raw_ids"])
        best, score = None, 0.0
        for old_gid, old in prev_members.items():
            j = len(new & old) / len(new | old)
            if j > score:
                best, score = old_gid, j
        if best is not None and score >= MATCH_THRESHOLD:
            mapping[g["group_id"]] = best
    return mapping


def carry_edits(prev, groups, pl_name, lead_of, today=None):
    """Returns (edits by new group_id, notes by raw_id, full edit log rows)."""
    today = today or date.today()
    if not prev:
        return {}, {}, []
    by_id = {g["group_id"]: g for g in groups}
    mapping = match_groups(prev["members"], groups)
    old_to_new = {v: k for k, v in mapping.items()}
    edits, log = {}, list(prev["log"])
    seen = {(r.get("Group ID"), r.get("Field"), str(r.get("To"))) for r in log}

    def add_log(gid, title, field, frm, to, status):
        k = (gid, FIELD_LABEL[field], str(to))
        if status == "Kept" and k in seen:
            return
        seen.add(k)
        log.append({"Logged On": today, "Group ID": gid, "Request": title, "Field": FIELD_LABEL[field],
                    "From": frm, "To": to, "Status": status})

    for old_gid, fields in prev["groups"].items():
        new_gid = old_to_new.get(old_gid)
        for field, value in fields.items():
            if new_gid is None:
                add_log(old_gid, prev["titles"].get(old_gid), field, None, value,
                        "Needs review: group no longer exists")
                continue
            g = by_id[new_gid]
            if field == "jira_id" and value == g["jira"]["jira_id"]:
                continue  # value came from the Jira sync, not a PM
            edits.setdefault(new_gid, {})[field] = value
            suggested = pl_name.get(g["classification"]["code"], "")
            frm = {"pl_override": suggested,
                   "reassign": lead_of.get(fields.get("pl_override") or suggested),
                   "jira_id": g["jira"]["jira_id"] or None}.get(field)
            add_log(new_gid, g["title"], field, frm, value, "Kept")
    raw_ids = {rid for g in groups for rid in g["raw_ids"]}
    notes = {rid: n for rid, n in prev["raw_notes"].items() if rid in raw_ids}
    for rid, n in notes.items():
        gid = next(g["group_id"] for g in groups if rid in g["raw_ids"])
        add_log(gid, rid, "notes_raw", None, n, "Kept")
    return edits, notes, log
