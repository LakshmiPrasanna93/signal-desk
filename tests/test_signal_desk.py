"""Signal Desk test suite: pipeline invariants, eval gates, PM edits, LLM path, workbook.

Run: python -m pytest -q
"""
import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest
from openpyxl import load_workbook

from signal_desk.classify import classify
from signal_desk.edits import carry_edits, read_previous
from signal_desk.llm import ChatClient, LLMNotConfigured, classify_llm
from signal_desk.normalize import normalize
from signal_desk.pipeline import ROOT, run

DATA = ROOT / "data"


@pytest.fixture(scope="session")
def res():
    return run()


@pytest.fixture(scope="session")
def pl_maps(res):
    pls = res["product_lines"]
    return {p["code"]: p["product_line"] for p in pls}, {p["product_line"]: p["lead"] for p in pls}


# ---------------------------------------------------------------- stage 2: normalize
def test_every_record_parses(res):
    assert not [n["raw_id"] for n in res["normalized"] if n["context"] == "PARSE_FALLBACK"]


def test_each_source_extracts_request_and_quote():
    form = normalize({"source": "Product Intake Form", "raw_text":
                      'Request: SSO login. Details: Customer reports: "IT needs Okta." Business impact: Blocking rollout.'})
    call = normalize({"source": "Call Recording", "raw_text":
                      'On the check-in call the customer raised webhooks. Sam Lee (IT Director): "We poll every minute." CSM follow-up: asked for examples.'})
    nps = normalize({"source": "NPS", "raw_text": 'NPS score: 4/10. Comment: "Exports lose filters. Please add better exports."'})
    assert (form["request"], form["customer_quote"]) == ("SSO login", "IT needs Okta.")
    assert (call["request"], call["customer_quote"]) == ("Webhooks", "We poll every minute.")
    assert (nps["request"], nps["nps_score"]) == ("Better exports", 4)


def test_unreadable_record_keeps_full_text():
    n = normalize({"source": "Email", "raw_text": "Can we get a dark theme?"})
    assert n["request"] == "Can we get a dark theme?" and n["context"] == "PARSE_FALLBACK"


# ---------------------------------------------------------------- stage 3: group
def test_every_request_in_exactly_one_group(res):
    ids = Counter(rid for g in res["groups"] for rid in g["raw_ids"])
    assert set(ids) == {r["raw_id"] for r in res["raw"]}
    assert max(ids.values()) == 1


def test_customer_count_is_unique_companies(res):
    by_id = {n["raw_id"]: n for n in res["normalized"]}
    for g in res["groups"]:
        assert g["n_customers"] == len({by_id[r]["company"] for r in g["raw_ids"]})
        assert g["n_customers"] <= g["n_requests"]


def test_groups_ranked_by_customers(res):
    counts = [g["n_customers"] for g in res["groups"]]
    assert counts == sorted(counts, reverse=True)


def test_lead_quote_comes_from_the_group(res):
    by_id = {n["raw_id"]: n for n in res["normalized"]}
    for g in res["groups"]:
        quotes = {by_id[r]["customer_quote"] for r in g["raw_ids"]}
        for a in g["anecdotes"]:
            assert a.split("”")[0].lstrip("“") in quotes


# ---------------------------------------------------------------- stage 4-6
def test_every_group_has_product_line_and_jira_state(res):
    for g in res["groups"]:
        c = g["classification"]
        assert c["code"] in {"ADM", "RPT", "INT", "WFL", "MOB"}
        assert 0 <= c["confidence"] <= 1
        assert g["jira"]["quarter"]


def test_classifier_examples():
    assert classify("SSO login with Okta for our users")["code"] == "ADM"
    assert classify("Scheduled email reports every Monday")["code"] == "RPT"
    assert classify("Webhooks instead of polling the API")["code"] == "INT"
    assert classify("Offline mode in the mobile app")["code"] == "MOB"
    assert classify("nothing relevant here")["code"] is None


def test_pipeline_is_deterministic(res):
    again = run()
    assert [(g["group_id"], g["title"], g["jira"]["jira_id"]) for g in again["groups"]] == \
           [(g["group_id"], g["title"], g["jira"]["jira_id"]) for g in res["groups"]]


# ---------------------------------------------------------------- eval gates
@pytest.fixture(scope="session")
def ev():
    from eval.evaluate import evaluate
    return {d.name: evaluate(d) for d in [DATA, *sorted(DATA.glob("dev_seed*"))]}


def test_gate_grouping_homogeneity(ev):
    assert all(r["homogeneity"] >= 0.95 for r in ev.values())


def test_gate_classification_accuracy(ev):
    assert all(r["class_accuracy_groups"] >= 0.90 for r in ev.values())


# ---------------------------------------------------------------- PM edits
def _prev(groups, edits=None, log=None):
    return {"groups": edits or {}, "members": {g["group_id"]: set(g["raw_ids"]) for g in groups},
            "raw_notes": {}, "titles": {g["group_id"]: g["title"] for g in groups}, "log": log or []}


def test_edits_carry_over_and_log_once(res, pl_maps):
    gid = res["groups"][19]["group_id"]
    prev = _prev(res["groups"], {gid: {"pl_override": "Admin & Access", "reassign": "Kevin Osei"}})
    edits, _, log = carry_edits(prev, res["groups"], *pl_maps)
    assert edits[gid] == {"pl_override": "Admin & Access", "reassign": "Kevin Osei"}
    assert len(log) == 2 and all(r["Status"] == "Kept" for r in log)
    _, _, log2 = carry_edits({**prev, "log": log}, res["groups"], *pl_maps)
    assert len(log2) == 2  # same edit seen again: not logged twice


def test_edit_on_dissolved_group_is_flagged(res, pl_maps):
    prev = _prev(res["groups"], {"G999": {"pl_override": "Admin & Access"}})
    prev["members"]["G999"] = {"R9999"}
    edits, _, log = carry_edits(prev, res["groups"], *pl_maps)
    assert "G999" not in edits and log[0]["Status"].startswith("Needs review")


def test_synced_jira_id_is_not_a_pm_edit(res, pl_maps):
    g = next(g for g in res["groups"] if g["jira"]["jira_id"])
    prev = _prev(res["groups"], {g["group_id"]: {"jira_id": g["jira"]["jira_id"]}})
    edits, _, log = carry_edits(prev, res["groups"], *pl_maps)
    assert not edits and not log


# ---------------------------------------------------------------- LLM path
class FakeLLM:
    def __init__(self, answers):
        self.answers = list(answers)

    def complete(self, prompt):
        return self.answers.pop(0)


def test_llm_classification_used_when_valid(res):
    out = classify_llm("mass update user details", res["product_lines"],
                       FakeLLM(['{"code": "ADM", "confidence": 0.9, "why": "user admin"}']))
    assert (out["code"], out["source"]) == ("ADM", "llm")


@pytest.mark.parametrize("bad", ["not json", '{"code": "XYZ"}', '{"confidence": 1}'])
def test_llm_bad_answer_falls_back_to_rules(res, bad):
    out = classify_llm("SSO login with Okta", res["product_lines"], FakeLLM([bad]))
    assert out["source"] == "rules (LLM fallback)" and out["code"] == "ADM"


def test_llm_needs_configuration(monkeypatch):
    for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(LLMNotConfigured):
        ChatClient()


# ---------------------------------------------------------------- workbook
@pytest.fixture(scope="session")
def workbook(tmp_path_factory):
    import build_workbook
    out = tmp_path_factory.mktemp("wb") / "signal_desk.xlsx"
    build_workbook.main(["--out", str(out), "--fresh"])
    return out


def test_workbook_has_every_stage_tab(workbook):
    names = load_workbook(workbook).sheetnames
    for tab in ["1_Raw Intake", "2_Normalized", "3_Grouped", "4_Classified", "5_Routed",
                "6_Jira Tracking", "7_Quarter View", "Eval", "Edit Log"]:
        assert tab in names


def test_final_product_line_follows_override(workbook):
    ws = load_workbook(workbook)["4_Classified"]
    assert ws["I2"].value == '=IF(H2<>"",H2,D2)'
    ws = load_workbook(workbook)["5_Routed"]
    assert ws["G2"].value == '=IF(F2<>"",F2,E2)'


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice not installed")
def test_override_flows_to_owner_when_calculated(workbook, tmp_path):
    wb = load_workbook(workbook)
    ws = wb["4_Classified"]
    row = next(r for r in range(2, ws.max_row + 1) if ws.cell(r, 4).value == "Workflow & Automation")
    gid = ws.cell(row, 1).value
    ws.cell(row, 8).value = "Admin & Access"
    src = tmp_path / "edited.xlsx"
    wb.save(src)
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir",
                    str(tmp_path / "calc"), str(src)], check=True, capture_output=True, timeout=180)
    calc = load_workbook(tmp_path / "calc" / "edited.xlsx", data_only=True)["5_Routed"]
    r = next(r for r in calc.iter_rows(min_row=2, values_only=True) if r[0] == gid)
    assert r[3] == "Admin & Access" and r[6] == "Priya Raman"
