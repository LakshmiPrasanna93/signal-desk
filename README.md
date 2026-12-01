# Signal Desk

**Turn scattered customer requests into owned, tracked, quarter-planned work.**

Customer requests arrive through CSM intake forms, recorded calls and NPS comments. Today someone pastes them into a spreadsheet, groups them by hand and guesses the owning team, and the customer's own words get lost on the way. Signal Desk automates that pipeline end to end. The output stays in Excel, where Customer Success, Product and Program Management already work.

[**Try the interactive demo**](https://lakshmiprasanna93.github.io/#signal-desk) · [Read the PRD](docs/PRD.md) · [Download the workbook](https://github.com/LakshmiPrasanna93/signal-desk/raw/main/output/signal_desk.xlsx)

> Prototype on synthetic data. All companies, people and product lines are fictional.

---

## Contents

[Problem](#problem) · [How it works](#how-it-works) · [Who can edit](#who-can-edit) · [Results](#results) · [Product decisions](#product-decisions) · [Run it](#run-it) · [Repo structure](#repo-structure) · [What's next](#whats-next)

## Problem

| Today | Result |
|---|---|
| Requests arrive from 3 sources in 3 formats | Manual re-typing into one sheet |
| Similar asks are grouped by hand | The same ask is split across rows, so demand is undercounted |
| Quotes and sources get dropped | Leads prioritize without evidence |
| The product line depends on who triages | Asks land with the wrong team, or no team |
| No link from ask → Jira → quarter | Program management can't say which customer asks ship this quarter |

## How it works

```mermaid
flowchart LR
    A[Intake form<br/>Call recordings<br/>NPS] --> B[1 Raw intake]
    B --> C[2 Normalize]
    C --> D[3 Group]
    D --> E[4 Classify]
    E --> F[5 Route]
    F --> G[6 Jira tracking]
    G --> H[7 Quarter view]
    PM((PM edits)) -. override product line .-> E
    PM -. reassign owner .-> F
    PM -. link Jira ID .-> G
```

Each stage is a tab in the workbook.

| Tab | What it shows |
|---|---|
| 1 Raw Intake | 300 requests as received, from 40 companies |
| 2 Normalized | Request, customer quote, context and NPS score for each record |
| 3 Grouped | 33 groups: unique customers, companies, requesters, source mix, customer quotes |
| 4 Classified | Suggested product line, confidence, runner-up and the reason |
| 5 Routed | Product line lead and current owner |
| 6 Jira Tracking | Jira ID, previous → current status, target quarter, last sync |
| 7 Quarter View | Groups and customers by product line × quarter; every ask committed this quarter and next |
| Eval | Accuracy against a hidden answer key |

## Who can edit

| Excel access | Who | Can do |
|---|---|---|
| Editor | PMs | Override the product line, reassign the owner to any PM, link a Jira ID, add notes (yellow columns) |
| Commenter or viewer | Everyone else | View, filter, comment |

Edits flow through formulas: override → final product line → owner → Jira tracking → quarter view.

## Results

Scored against a hidden answer key the pipeline never sees. The grouping threshold was tuned on two separate dev sets, then run once on the main set.

| | Main set | Dev set (seed 7) | Dev set (seed 11) |
|---|---|---|---|
| Groups / true themes | 33 / 29 | 32 / 29 | 33 / 28 |
| Grouping homogeneity (1 = no wrong merges) | 0.987 | 0.995 | 1.000 |
| Grouping completeness (1 = no splits) | 0.979 | 0.986 | 0.989 |
| Product-line accuracy (groups) | 97% | 94% | 100% |

- The one main-set miss ("mass update user details", classified as Workflow instead of Admin) was **80% confident**. Confidence alone would not have caught it, which is why PMs can edit.
- Synthetic data reuses a fixed set of phrasings, so these scores are an upper bound. Real feedback is messier.

## Product decisions

- **Excel, not a dashboard.** Every user already works there, and each stage stays inspectable.
- **No review gate.** Owners fix misfits in their own queue; no central reviewer approves every group.
- **Precision over recall in grouping.** A wrong merge hides demand; an extra split is easy to spot.
- **Unique customers, not request volume.** One loud customer shouldn't look like broad demand.
- **Offline first.** TF-IDF clustering and keyword rules run anywhere and set the baseline an LLM version must beat.

Full trade-offs are in the [PRD](docs/PRD.md#9-key-decisions-and-trade-offs).

## Run it

Requires Python 3.10+.

```bash
pip install -r requirements.txt

# 1. Generate data: main set, then two dev sets
python data/generate_dataset.py
python data/generate_dataset.py 7
python data/generate_dataset.py 11

# 2. Run the pipeline and score it
python -m signal_desk.pipeline
python -m eval.evaluate

# 3. Build the workbook → output/signal_desk.xlsx
python build_workbook.py
```

## Repo structure

```
data/
  generate_dataset.py   synthetic requests, companies, product lines, answer key
  pm_roster.csv         PMs and leads per product line
signal_desk/
  normalize.py          stage 2: extract request, quote and context per source
  group.py              stage 3: TF-IDF + agglomerative clustering
  classify.py           stage 4: product-line rules with confidence
  jira_mock.py          stage 6: deterministic mock Jira sync
  pipeline.py           runs stages 2–6
eval/
  evaluate.py           grouping and classification metrics
build_workbook.py       builds the workbook (stages 5 and 7 are Excel formulas)
docs/PRD.md             product requirements
output/                 workbook and results
```

## What's next

1. LLM extraction and classification behind the same interfaces, scored by the same eval
2. Real connectors: intake form, call transcripts, NPS tool, Jira API
3. Keep PM edits across pipeline runs, with an edit log
4. Notify CSMs when their customer's ask is committed or shipped

---

Built by **Lakshmi Prasanna**, Senior Product Manager · [Portfolio](https://lakshmiprasanna93.github.io) · [LinkedIn](https://www.linkedin.com/in/lakshmi-prasanna-33449879/) · [GitHub](https://github.com/LakshmiPrasanna93)
