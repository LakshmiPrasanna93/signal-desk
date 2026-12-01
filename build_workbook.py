"""Build the Signal Desk workbook: one tab per pipeline stage.

Run after:  python -m signal_desk.pipeline  &&  python -m eval.evaluate
PM-editable fields are yellow. Access is set when sharing the file: PMs get edit access,
everyone else gets comment or view access.
Edits flow downstream through formulas (override -> final product line -> owner -> Jira -> quarter view).
"""
import json
import math
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from signal_desk.jira_mock import CURRENT_Q, LAST_SYNC, NEXT_Q, NOT_PICKED
from signal_desk.edits import LOG_HEADERS, carry_edits, read_previous
from signal_desk.pipeline import run

ROOT = Path(__file__).parent
OUT = ROOT / "output" / "signal_desk.xlsx"

FONT = "Arial"
NAVY = "1F3A5F"
HDR_FILL = PatternFill("solid", start_color=NAVY)
PM_HDR_FILL = PatternFill("solid", start_color="B7791F")
PM_FILL = PatternFill("solid", start_color="FFF4CC")
CALC_FILL = PatternFill("solid", start_color="EEF2F7")
HDR_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
BODY = Font(name=FONT, size=10)
BOLD = Font(name=FONT, size=10, bold=True)
H1 = Font(name=FONT, bold=True, size=16, color=NAVY)
H2 = Font(name=FONT, bold=True, size=12, color=NAVY)
NOTE = Font(name=FONT, italic=True, size=9, color="666666")
BORDER = Border(bottom=Side(style="thin", color="D0D7E2"))
TOP = Alignment(vertical="top", wrap_text=True)
QUARTERS = [CURRENT_Q, NEXT_Q, "Q2 2027", "Backlog", NOT_PICKED]


def d(s):
    return date.fromisoformat(s) if isinstance(s, str) and s else s


def est_lines(text, width):
    if text is None:
        return 1
    chars = max(int(width * 1.15), 8)
    return sum(max(1, math.ceil(len(seg) / chars)) for seg in str(text).split("\n"))


def sheet(wb, title, cols, rows, pm_cols=(), calc_cols=(), max_height=150):
    """cols: list of (header, width). rows: list of lists (values or '=formulas')."""
    ws = wb.create_sheet(title)
    for c, (h, w) in enumerate(cols, 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font = HDR_FONT
        cell.fill = PM_HDR_FILL if h in pm_cols else HDR_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = w
    for r, row in enumerate(rows, 2):
        lines = 1
        for c, v in enumerate(row, 1):
            h, w = cols[c - 1]
            cell = ws.cell(row=r, column=c, value=v)
            cell.font, cell.border, cell.alignment = BODY, BORDER, TOP
            if isinstance(v, date):
                cell.number_format = "yyyy-mm-dd"
            if h in pm_cols:
                cell.fill = PM_FILL
            elif h in calc_cols:
                cell.fill = CALC_FILL
            if not (isinstance(v, str) and v.startswith("=")):
                lines = max(lines, est_lines(v, w))
        ws.row_dimensions[r].height = min(max_height, 14 * lines + 4)
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows) + 1}"
    return ws


def dropdown(ws, col_letter, n_rows, source):
    dv = DataValidation(type="list", formula1=source, allow_blank=True,
                        showErrorMessage=True, errorTitle="Pick from the list",
                        error="Choose a value from the dropdown.")
    ws.add_data_validation(dv)
    dv.add(f"{col_letter}2:{col_letter}{n_rows + 1}")


# ------------------------------------------------------------------ tabs
def readme(wb, n_groups):
    ws = wb.active
    ws.title = "README"
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 100
    ws["A1"], ws["A1"].font = "Signal Desk", H1
    ws["A2"] = "Customer request pipeline: collect → group → classify → route → track → plan"
    ws["A2"].font = BODY
    ws["A3"], ws["A3"].font = "Prototype on synthetic data. All companies, people and product lines are fictional.", NOTE

    r = 5
    ws.cell(row=r, column=1, value="Stages").font = H2
    stages = [
        ("1_Raw Intake", "Requests as received: Product Intake Form (CSM-filled), Call Recording, NPS."),
        ("2_Normalized", "One clean row per request: request, customer quote, context, NPS score, group."),
        ("3_Grouped", "Similar requests merged: customer count, companies, requesters, sources, anecdotes."),
        ("4_Classified", "Suggested product line + confidence. PMs can override; Final Product Line follows the override."),
        ("5_Routed", "Final product line → its lead. PMs can reassign to any PM; Owner follows the reassignment."),
        ("6_Jira Tracking", "Mock Jira sync: ID, previous vs current status, target quarter, last synced."),
        ("7_Quarter View", "Program management: customer asks in the current and next quarter, by product line."),
        ("Eval", "Grouping and classification accuracy against the hidden answer key."),
        ("Edit Log", "Every PM edit, logged the first run it appears. PM edits are kept when the pipeline re-runs."),
    ]
    for tab, desc in stages:
        r += 1
        ws.cell(row=r, column=1, value=tab).font = BOLD
        ws.cell(row=r, column=2, value=desc).font = BODY

    r += 2
    ws.cell(row=r, column=1, value="Who can edit").font = H2
    rules = [
        ("PMs", "Edit access to the file. Edit the yellow columns to fix a product line, reassign an owner or link a Jira."),
        ("Everyone else", "Comment or view access to the file."),
        ("Yellow columns", "PM edit fields: Product Line Override, Reassign To, Jira ID, PM Notes. Dropdowns keep values valid."),
        ("Grey columns", "Formulas. They update automatically when a PM edits a yellow column upstream."),
    ]
    for k, v in rules:
        r += 1
        ws.cell(row=r, column=1, value=k).font = BOLD
        c = ws.cell(row=r, column=2, value=v)
        c.font, c.alignment = BODY, Alignment(wrap_text=True)
        if k == "Yellow columns":
            ws.cell(row=r, column=1).fill = PM_FILL
        if k == "Grey columns":
            ws.cell(row=r, column=1).fill = CALC_FILL

    r += 2
    ws.cell(row=r, column=1, value="Summary").font = H2
    summary = [
        ("Raw requests", "=COUNTA('1_Raw Intake'!A:A)-1", None),
        ("  Product Intake Form", "=COUNTIF('1_Raw Intake'!B:B,\"Product Intake Form\")", None),
        ("  Call Recording", "=COUNTIF('1_Raw Intake'!B:B,\"Call Recording\")", None),
        ("  NPS", "=COUNTIF('1_Raw Intake'!B:B,\"NPS\")", None),
        ("Companies", "=COUNTA(Companies!A:A)-1", None),
        ("Request groups", "=COUNTA('3_Grouped'!A:A)-1", None),
        ("Groups with a Jira", "=COUNTIF('6_Jira Tracking'!F:F,\"?*\")", None),
        (f"Groups in {CURRENT_Q}", f"=COUNTIF('6_Jira Tracking'!J:J,\"{CURRENT_Q}\")", None),
        (f"Groups in {NEXT_Q}", f"=COUNTIF('6_Jira Tracking'!J:J,\"{NEXT_Q}\")", None),
        ("Last Jira sync", LAST_SYNC, "yyyy-mm-dd"),
    ]
    for label, f, fmt in summary:
        r += 1
        ws.cell(row=r, column=1, value=label).font = BODY
        c = ws.cell(row=r, column=2, value=f)
        c.font, c.alignment = BODY, Alignment(horizontal="left")
        if fmt:
            c.number_format = fmt


def build(res, ev, prev=None, today=None):
    norm, groups = res["normalized"], res["groups"]
    pls, roster = res["product_lines"], res["pm_roster"]
    pl_name = {p["code"]: p["product_line"] for p in pls}
    lead_of = {p["product_line"]: p["lead"] for p in pls}
    n = len(groups)
    edits, raw_notes, log = carry_edits(prev, groups, pl_name, lead_of, today)
    E = lambda g, f: edits.get(g["group_id"], {}).get(f)

    wb = Workbook()
    readme(wb, n)

    # PM roster
    ws = sheet(wb, "PM Roster", [("PM", 20), ("Role", 10), ("Product Line", 26)],
               [[p["pm"], p["role"], pl_name[p["product_line_code"]]] for p in roster])
    roster_rng = f"'PM Roster'!$A$2:$A${len(roster) + 1}"

    ws = sheet(wb, "Product Lines", [("Code", 8), ("Product Line", 26), ("Lead", 18), ("Scope", 70)],
               [[p["code"], p["product_line"], p["lead"], p["scope"]] for p in pls])
    pl_rng = f"'Product Lines'!$B$2:$B${len(pls) + 1}"

    ws = sheet(wb, "Companies",
               [("ID", 8), ("Company", 28), ("Segment", 14), ("Region", 16), ("ARR Band", 14), ("CSM", 18)],
               [[c["company_id"], c["company"], c["segment"], c["region"], c["arr_band"], c["csm"]]
                for c in res["companies"]])

    # 1 raw
    raw = sorted(res["raw"], key=lambda x: (x["received_date"], x["raw_id"]))
    ws = sheet(wb, "1_Raw Intake",
               [("Raw ID", 9), ("Source", 20), ("Received", 12), ("Company", 26), ("Requester", 18),
                ("Requester Title", 22), ("CSM", 16), ("CSM Priority", 11), ("Raw Text", 90)],
               [[x["raw_id"], x["source"], d(x["received_date"]), x["company"], x["requester"],
                 x["requester_title"], x["csm"], x["csm_priority"], x["raw_text"]] for x in raw])

    # 2 normalized
    nrows = sorted(norm, key=lambda x: (x["group_id"], x["received_date"]))
    ws = sheet(wb, "2_Normalized",
               [("Raw ID", 9), ("Group ID", 9), ("Source", 18), ("Received", 12), ("Company", 24),
                ("Requester", 18), ("Request", 40), ("Customer Quote", 55), ("Context", 30),
                ("NPS Score", 9), ("PM Notes", 30)],
               [[x["raw_id"], x["group_id"], x["source"], d(x["received_date"]), x["company"],
                 x["requester"], x["request"], x["customer_quote"], x["context"], x["nps_score"], raw_notes.get(x["raw_id"])]
                for x in nrows], pm_cols={"PM Notes"})

    # 3 grouped
    ws = sheet(wb, "3_Grouped",
               [("Group ID", 9), ("Request", 34), ("# Requests", 10), ("# Customers", 11),
                ("# Enterprise", 11), ("Companies", 28), ("Requesters", 34), ("Sources", 24),
                ("Customer Anecdotes", 70), ("First Seen", 12), ("Last Seen", 12), ("Avg NPS", 9),
                ("PM Notes", 30)],
               [[g["group_id"], g["title"],
                 f"=COUNTIF('2_Normalized'!B:B,A{i})", g["n_customers"], g["n_enterprise"],
                 "\n".join(g["companies"]), "\n".join(g["requesters"]), g["sources"],
                 "\n".join(g["anecdotes"]), d(g["first_seen"]), d(g["last_seen"]), g["avg_nps"], E(g, "notes_grouped")]
                for i, g in enumerate(groups, 2)],
               pm_cols={"PM Notes"}, calc_cols={"# Requests"}, max_height=180)

    # 4 classified
    rows = []
    for i, g in enumerate(groups, 2):
        c = g["classification"]
        rows.append([g["group_id"], g["title"], f"=INDEX('3_Grouped'!D:D,MATCH(A{i},'3_Grouped'!A:A,0))",
                     pl_name.get(c["code"], "Unclassified"), c["confidence"],
                     pl_name.get(c["runner_up"], "") if c["runner_up"] else "",
                     c["why"], E(g, "pl_override"), f'=IF(H{i}<>"",H{i},D{i})', E(g, "notes_classified")])
    ws = sheet(wb, "4_Classified",
               [("Group ID", 9), ("Request", 36), ("# Customers", 11), ("Suggested Product Line", 24),
                ("Confidence", 11), ("Runner-up", 22), ("Why", 40), ("Product Line Override", 24),
                ("Final Product Line", 24), ("PM Notes", 30)], rows,
               pm_cols={"Product Line Override", "PM Notes"},
               calc_cols={"# Customers", "Final Product Line"})
    for r in range(2, n + 2):
        ws.cell(row=r, column=5).number_format = "0%"
    dropdown(ws, "H", n, pl_rng)
    ws["H1"].comment = Comment("PMs: pick the right product line if the suggestion is wrong. "
                               "Leave blank to accept the suggestion.", "Signal Desk")

    # 5 routed
    rows = []
    for i, g in enumerate(groups, 2):
        rows.append([g["group_id"], g["title"],
                     f"=INDEX('3_Grouped'!D:D,MATCH(A{i},'3_Grouped'!A:A,0))",
                     f"=INDEX('4_Classified'!I:I,MATCH(A{i},'4_Classified'!A:A,0))",
                     f"=IFERROR(INDEX('Product Lines'!C:C,MATCH(D{i},'Product Lines'!B:B,0)),\"Unassigned\")",
                     E(g, "reassign"), f'=IF(F{i}<>"",F{i},E{i})',
                     f"=IFERROR(INDEX('PM Roster'!C:C,MATCH(G{i},'PM Roster'!A:A,0)),\"\")", E(g, "notes_routed")])
    ws = sheet(wb, "5_Routed",
               [("Group ID", 9), ("Request", 36), ("# Customers", 11), ("Product Line", 24),
                ("Product Line Lead", 18), ("Reassign To", 18), ("Owner", 18), ("Owner's Team", 24),
                ("PM Notes", 30)], rows,
               pm_cols={"Reassign To", "PM Notes"},
               calc_cols={"# Customers", "Product Line", "Product Line Lead", "Owner", "Owner's Team"})
    dropdown(ws, "F", n, roster_rng)
    ws["F1"].comment = Comment("PMs: pick any PM to hand this over. Leave blank to keep the lead.",
                               "Signal Desk")

    # 6 jira
    rows = []
    for i, g in enumerate(groups, 2):
        j = g["jira"]
        rows.append([g["group_id"], g["title"],
                     f"=INDEX('5_Routed'!D:D,MATCH(A{i},'5_Routed'!A:A,0))",
                     f"=INDEX('5_Routed'!G:G,MATCH(A{i},'5_Routed'!A:A,0))",
                     f"=INDEX('3_Grouped'!D:D,MATCH(A{i},'3_Grouped'!A:A,0))",
                     E(g, "jira_id") or j["jira_id"] or None, j["prev_status"] or None, j["status"] or None,
                     f'=IF(AND(G{i}<>"",G{i}<>H{i}),G{i}&" → "&H{i},"")',
                     j["quarter"], d(j["last_synced"]), E(g, "notes_jira")])
    ws = sheet(wb, "6_Jira Tracking",
               [("Group ID", 9), ("Request", 36), ("Product Line", 24), ("Owner", 18), ("# Customers", 11),
                ("Jira ID", 11), ("Previous Status", 13), ("Current Status", 13), ("Changed Since Last Sync", 22),
                ("Target Quarter", 13), ("Last Synced", 12), ("PM Notes", 30)], rows,
               pm_cols={"Jira ID", "PM Notes"},
               calc_cols={"Product Line", "Owner", "# Customers", "Changed Since Last Sync"})
    ws["F1"].comment = Comment("PMs: add the Jira key when you create a ticket. "
                               "Status and quarter come from the Jira sync.", "Signal Desk")

    quarter_view(wb, groups, pls)
    eval_tab(wb, ev)
    edit_log(wb, log)
    return wb


def quarter_view(wb, groups, pls):
    ws = wb.create_sheet("7_Quarter View")
    ws.column_dimensions["A"].width = 26
    for col in "BCDEFGHI":
        ws.column_dimensions[col].width = 15
    ws.column_dimensions["C"].width = 36
    ws["A1"], ws["A1"].font = "Quarter View — customer asks by delivery quarter", H1
    ws["A2"] = f"Current quarter: {CURRENT_Q}   ·   Next quarter: {NEXT_Q}   ·   Last Jira sync: {LAST_SYNC.isoformat()}"
    ws["A2"].font = BODY
    J = "'6_Jira Tracking'"

    def matrix(top, title, kind):
        ws.cell(row=top, column=1, value=title).font = H2
        hdr = top + 1
        ws.cell(row=hdr, column=1, value="Product Line")
        for c, q in enumerate(QUARTERS + ["Total"], 2):
            ws.cell(row=hdr, column=c, value=q)
        for c in range(1, len(QUARTERS) + 3):
            cell = ws.cell(row=hdr, column=c)
            cell.font, cell.fill = HDR_FONT, HDR_FILL
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
        for i, p in enumerate(pls):
            r = hdr + 1 + i
            ws.cell(row=r, column=1, value=p["product_line"]).font = BODY
            for c in range(2, len(QUARTERS) + 2):
                q = f"{get_column_letter(c)}${hdr}"
                f = (f"=COUNTIFS({J}!$C:$C,$A{r},{J}!$J:$J,{q})" if kind == "count"
                     else f"=SUMIFS({J}!$E:$E,{J}!$C:$C,$A{r},{J}!$J:$J,{q})")
                ws.cell(row=r, column=c, value=f).font = BODY
            tc = len(QUARTERS) + 2
            ws.cell(row=r, column=tc, value=f"=SUM(B{r}:{get_column_letter(tc - 1)}{r})").font = BOLD
        tr = hdr + 1 + len(pls)
        ws.cell(row=tr, column=1, value="Total").font = BOLD
        for c in range(2, len(QUARTERS) + 3):
            L = get_column_letter(c)
            ws.cell(row=tr, column=c, value=f"=SUM({L}{hdr + 1}:{L}{tr - 1})").font = BOLD
            ws.cell(row=tr, column=c).border = Border(top=Side(style="thin", color=NAVY))
        return tr

    end = matrix(4, "Request groups", "count")
    ws.cell(row=end + 1, column=1, value="Counts follow PM edits to product line (tab 4).").font = NOTE
    end = matrix(end + 3, "Customers asking (sum of # Customers per group)", "sum")
    ws.cell(row=end + 1, column=1,
            value="A customer asking for two groups counts twice here.").font = NOTE

    top = end + 3
    ws.cell(row=top, column=1, value=f"Committed customer asks: {CURRENT_Q} and {NEXT_Q}").font = H2
    hdr = top + 1
    heads = ["Target Quarter", "Group ID", "Request", "Product Line", "Owner", "Jira ID",
             "Current Status", "# Customers", "# Enterprise"]
    for c, h in enumerate(heads, 1):
        cell = ws.cell(row=hdr, column=c, value=h)
        cell.font, cell.fill = HDR_FONT, HDR_FILL
        cell.alignment = Alignment(wrap_text=True)
    # rows are chosen by synced quarter (a Jira field, not PM-edited); everything else is a live lookup
    picked = [g for g in groups if g["jira"]["quarter"] in (CURRENT_Q, NEXT_Q)]
    picked.sort(key=lambda g: (QUARTERS.index(g["jira"]["quarter"]), -g["n_customers"]))
    for i, g in enumerate(picked):
        r = hdr + 1 + i
        m = f"MATCH($B{r},{J}!$A:$A,0)"
        vals = [g["jira"]["quarter"], g["group_id"],
                f"=INDEX({J}!$B:$B,{m})", f"=INDEX({J}!$C:$C,{m})", f"=INDEX({J}!$D:$D,{m})",
                f"=INDEX({J}!$F:$F,{m})&\"\"", f"=INDEX({J}!$H:$H,{m})&\"\"", f"=INDEX({J}!$E:$E,{m})",
                f"=INDEX('3_Grouped'!$E:$E,MATCH($B{r},'3_Grouped'!$A:$A,0))"]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font, cell.border = BODY, BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        ws.row_dimensions[r].height = 28
    ws.freeze_panes = "A4"


def eval_tab(wb, ev):
    ws = wb.create_sheet("Eval")
    ws.column_dimensions["A"].width = 34
    for col in "BCDEFG":
        ws.column_dimensions[col].width = 16
    ws["A1"], ws["A1"].font = "Eval — pipeline vs hidden answer key", H1
    ws["A2"] = ("Scored by eval/evaluate.py at build time (static values). Grouping threshold was tuned on the "
                "dev sets only; the main set was never used for tuning.")
    ws["A2"].font = NOTE
    sets = list(ev)
    hdr = 4
    ws.cell(row=hdr, column=1, value="Metric")
    for c, s in enumerate(sets, 2):
        ws.cell(row=hdr, column=c, value="Main set" if s == "main" else s.replace("_", " "))
    for c in range(1, len(sets) + 2):
        ws.cell(row=hdr, column=c).font = HDR_FONT
        ws.cell(row=hdr, column=c).fill = HDR_FILL
    metrics = [
        ("Requests", "requests", "0"), ("True themes (answer key)", "true_themes", "0"),
        ("Groups produced", "groups", "0"),
        ("Grouping: adjusted Rand index", "ari", "0.000"),
        ("Grouping: homogeneity (no wrong merges = 1)", "homogeneity", "0.000"),
        ("Grouping: completeness (no splits = 1)", "completeness", "0.000"),
        ("Groups mixing two+ themes", lambda r: len(r["wrong_merges"]), "0"),
        ("Themes split across groups", lambda r: len(r["split_themes"]), "0"),
        ("Classification accuracy (groups)", "class_accuracy_groups", "0.0%"),
        ("Classification accuracy (requests)", "class_accuracy_requests", "0.0%"),
        ("Groups with confidence < 60%", "low_confidence_groups", "0"),
    ]
    for i, (label, k, fmt) in enumerate(metrics, hdr + 1):
        ws.cell(row=i, column=1, value=label).font = BODY
        for c, s in enumerate(sets, 2):
            v = k(ev[s]) if callable(k) else ev[s][k]
            cell = ws.cell(row=i, column=c, value=v)
            cell.font, cell.number_format = BODY, fmt
    r = hdr + len(metrics) + 2

    main = ev["main"]
    ws.cell(row=r, column=1, value="Classification confusion (main set, groups) — rows: true, columns: predicted").font = H2
    codes = list(main["confusion"])
    r += 1
    ws.cell(row=r, column=1, value="True \\ Predicted")
    for c, p in enumerate(codes, 2):
        ws.cell(row=r, column=c, value=p)
    for c in range(1, len(codes) + 2):
        ws.cell(row=r, column=c).font = HDR_FONT
        ws.cell(row=r, column=c).fill = HDR_FILL
    for t in codes:
        r += 1
        ws.cell(row=r, column=1, value=t).font = BOLD
        for c, p in enumerate(codes, 2):
            cell = ws.cell(row=r, column=c, value=main["confusion"][t][p])
            cell.font = BOLD if t == p else BODY
            if t == p:
                cell.fill = CALC_FILL
    r += 2
    ws.cell(row=r, column=1, value="Known errors on the main set (why PM edits exist)").font = H2
    for m in main["misclassified"]:
        r += 1
        ws.cell(row=r, column=1, value=f"{m['group_id']} misclassified").font = BODY
        ws.cell(row=r, column=2, value=f"“{m['title']}”: predicted {m['predicted']} "
                                       f"({m['confidence']:.0%}), true {m['true']}").font = BODY
    for w in main["wrong_merges"]:
        r += 1
        ws.cell(row=r, column=1, value=f"{w['group_id']} mixes themes").font = BODY
        ws.cell(row=r, column=2, value=f"“{w['title']}”: " + ", ".join(
            f"{k} ×{v}" for k, v in w["themes"].items())).font = BODY
    r += 2
    ws.cell(row=r, column=1, value=("Note: synthetic data reuses a fixed set of phrasings per theme, so these scores "
                                    "are an upper bound. Real feedback is messier.")).font = NOTE


def edit_log(wb, log):
    rows = [[r.get(h) for h in LOG_HEADERS] for r in log]
    ws = sheet(wb, "Edit Log", list(zip(LOG_HEADERS, [12, 9, 40, 22, 24, 24, 30])), rows)
    for r in range(2, len(rows) + 2):
        ws.cell(row=r, column=1).number_format = "yyyy-mm-dd"
    if not rows:
        ws["A2"] = "No PM edits yet. Edits to yellow columns appear here after the next pipeline run."
        ws["A2"].font = NOTE
    return ws


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Build the Signal Desk workbook.")
    ap.add_argument("--out", default=str(OUT), help="workbook path (default: output/signal_desk.xlsx)")
    ap.add_argument("--fresh", action="store_true", help="ignore PM edits in the existing workbook")
    args = ap.parse_args(argv)
    out = Path(args.out)
    prev = None if args.fresh else read_previous(out)  # keep PM edits from the last run
    res = run()
    ev = json.loads((ROOT / "output" / "eval_results.json").read_text())
    wb = build(res, ev, prev)
    out.parent.mkdir(exist_ok=True)
    wb.save(out)
    print(out if prev else f"{out}  (fresh build: no previous PM edits)")


if __name__ == "__main__":
    main()
