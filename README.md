# Signal Desk

**Turn scattered customer requests into owned, tracked, quarter-planned work.**

[**Try the interactive demo**](https://lakshmiprasanna93.github.io/#signal-desk) · [Read the PRD](docs/PRD.md) · [Download the workbook](https://github.com/LakshmiPrasanna93/signal-desk/raw/main/output/signal_desk.xlsx)

![A PM fixes a misclassified request group in the Signal Desk demo](docs/images/pm-override.png)
<sub>A PM corrects the one group the rules got wrong. The fix flows to the owner, Jira tracking and the quarter view.</sub>

---

## Contents

[Executive summary](#executive-summary) · [Problem and target user](#problem-and-target-user) · [My role](#my-role) · [Product decisions](#product-decisions) · [Evidence and results](#evidence-and-results) · [Limitations](#limitations) · [Next decision](#next-decision) · [Technical documentation](#technical-documentation)

## Executive summary

Customer requests arrive through CSM intake forms, recorded calls and NPS comments. Today someone pastes them into a spreadsheet, groups them by hand and guesses the owning team, and the customer's own words get lost on the way. Signal Desk automates that pipeline end to end: it groups similar requests, counts unique customers, keeps their quotes, suggests the product line, routes each group to an owner, tracks the linked Jira ticket and shows what is committed per quarter. The output stays in Excel, where Customer Success, Product and Program Management already work.

On 300 synthetic requests from 40 companies it classifies 97% of request groups to the right product line, and PMs can fix the rest in place without losing their edits on the next run.

## Problem and target user

**Who:** Customer Success (CSMs who log requests), PMs and product line leads (who own and prioritise them) and Program Management (who track what ships each quarter).

| Today | Result |
|---|---|
| Requests arrive from 3 sources in 3 formats | Manual re-typing into one sheet |
| Similar asks are grouped by hand | The same ask is split across rows, so demand is undercounted |
| Quotes and sources get dropped | Leads prioritize without evidence |
| The product line depends on who triages | Asks land with the wrong team, or no team |
| No link from ask → Jira → quarter | Program management can't say which customer asks ship this quarter |

## My role

| | |
|---|---|
| **My contribution** | I chose the problem and made the product calls: which three sources to combine, Excel instead of a dashboard, no review gate, and edit access for PMs only. |
| **Development** | AI-assisted, under my direction. |
| **AI in the product** | **Not in the demo or the results.** Both use text clustering and keyword rules. An optional LLM classifier is built, but it hasn't been scored. |
| **Evidence and docs** | [PRD](docs/PRD.md) · [accuracy against a hidden answer key](#evidence-and-results), on synthetic data · 23 tests. Not tried on real feedback yet. |

## Product decisions

- **Excel, not a dashboard.** Every user already works there, and each stage stays inspectable.
- **No review gate.** Owners fix misfits in their own queue; no central reviewer approves every group.
- **Precision over recall in grouping.** A wrong merge hides demand; an extra split is easy to spot.
- **Unique customers, not request volume.** One loud customer shouldn't look like broad demand.
- **Demand informs the roadmap; it doesn't set it.** The [decision scenario](#decision-scenario-why-the-most-requested-feature-waits-a-quarter) below shows the most-requested feature going behind two smaller asks.
- **Offline first.** TF-IDF clustering and keyword rules run anywhere and set the baseline an LLM version must beat.

**Who can edit**

| Excel access | Who | Can do |
|---|---|---|
| Editor | PMs | Override the product line, reassign the owner to any PM, link a Jira ID, add notes (yellow columns) |
| Commenter or viewer | Everyone else | View, filter, comment |

- Edits flow through formulas: override → final product line → owner → Jira tracking → quarter view.
- **Edits survive re-runs.** When the pipeline rebuilds the workbook, it reads the yellow columns from the previous version and carries each edit to the matching group (matched by the requests it contains), so new data never wipes a PM's fix.
- **Every edit is logged** in the Edit Log tab. If a group no longer exists, its edit is flagged "Needs review" instead of being dropped silently.

Full trade-offs are in the [PRD](docs/PRD.md#9-key-decisions-and-trade-offs).

### Decision scenario: why the most-requested feature waits a quarter

*Fictional scenario. Customer counts, ARR bands, quotes, delivery quarters and statuses come from the synthetic workbook. Renewal dates, security-review needs, the company goal, effort and capacity are assumptions added for this example; the workbook does not score priorities.*

**The setup:** one shared team has 16 engineer-weeks for Q4 2026. The company goal is to win and keep larger, regulated customers. Demand alone says build scheduled email reports.

| | Scheduled email reports | Public API with higher rate limits | Admin audit log |
|---|---|---|---|
| **Customers asking** | **21** | 8 | 5 |
| **Revenue exposure** (renewals at risk by end of Q1) | $150–350k: two customers raised it at renewal | $100–250k: one customer raised it at renewal | **$1.5M+**: two enterprise customers renew in Q1 and need it to pass security review |
| **Compliance risk** | Low: three customers tagged it compliance, but their quotes describe saving time | Low | **High**: four of five cite auditors or a compliance requirement |
| **Strategic alignment** | Medium: helps every segment, wins no regulated deal | Medium: integrations make larger customers stickier | **High**: a requirement for regulated buyers |
| **Engineering effort** | 12 weeks | 8 weeks | **6 weeks** |
| **Workaround today** | Export and email by hand | Partial: CSV export | None: past changes can't be reconstructed |
| **Decision** | **Q1 2027** (To Do) | **Q4 2026, second** (In Progress) | **Q4 2026, first** (In Review) |

- **Audit log goes first with the fewest customers.** It protects the most revenue at risk for the least effort, and it has a deadline: it must ship before the Q1 renewals.
- **Total ARR would have given the wrong answer.** The 21 customers asking for reports are worth $5M+, against $1.7M+ for the audit log. But in this scenario most of them would renew without scheduled reports. What counts is the revenue that depends on the decision.
- **The second slot is a capacity call, not a clear win.** Reports beat the API on demand and slightly on revenue, but need 12 weeks and only 10 remain. The API fits in 8.
- **The cost of waiting is real.** 21 customers keep emailing reports by hand for another quarter. Reports get a committed Q1 2027 date, and CSMs contact the two customers who raised it at renewal first.
- **What would change the decision:** the two enterprise renewals move past Q1, an existing export satisfies their auditors, or a useful first version of reports fits in 10 weeks. The last one would put reports ahead of the API.

#### How I would check whether the decision was right

***Proposed measures, not results.** The scenario is fictional, so nothing below has been measured. Targets are assumptions, set before the outcome is known.*

| Question | Proposed measure | Target | Check at | If it misses |
|---|---|---|---|---|
| **Did customers pass their security reviews?** | The two enterprise customers whose review depends on the audit log | 2 of 2 pass, with no open audit-log finding | Each review, before renewal | Find out if the log lacked something or another gap blocked them |
| **Were the at-risk renewals retained?** | ARR renewed ÷ ARR at risk, for those two customers | Both renew, $1.5M+ kept | End of Q1 2027 | Ask each buyer why; revisit how revenue exposure was judged |
| **Did customers accept the later reporting date?** | CSM-logged replies from all 21 customers, plus renewals for the two who raised it | At least 17 of 21 accept Q1 2027; both renew | Replies: end of Q4 2026. Renewals: end of Q1 2027 | Bring forward a smaller first version of reports |
| **Did delivery stay within capacity?** | Actual ÷ planned engineer-weeks, and ship dates | Both ship in Q4 2026, within the 16 weeks available (14 planned) | End of Q4 2026 | Re-estimate reports before confirming its Q1 date |

- **A renewal alone doesn't prove the decision right.** Customers renew for many reasons, so I would ask both enterprise buyers whether the audit log affected their choice. If neither says yes, the revenue case was overstated, even with the ARR kept.
- **Judge the decision and the delivery separately.** Shipping on time shows good execution. Only the first three questions show whether it was the right thing to build.

## Evidence and results

Scored against a hidden answer key the pipeline never sees. The grouping threshold was tuned on two separate dev sets, then run once on the main set.

| | Main set | Dev set (seed 7) | Dev set (seed 11) |
|---|---|---|---|
| Groups / true themes | 33 / 29 | 32 / 29 | 33 / 28 |
| Grouping homogeneity (1 = no wrong merges) | 0.987 | 0.995 | 1.000 |
| Grouping completeness (1 = no splits) | 0.979 | 0.986 | 0.989 |
| Product-line accuracy (groups) | 97% | 94% | 100% |

- The one main-set miss ("mass update user details", classified as Workflow instead of Admin) was **80% confident**. Confidence alone would not have caught it, which is why PMs can edit.
- **Two of 33 groups (6%) contain a wrong merge, just missing the PRD target of ≤ 5%:** "Localised mobile app" absorbed four requests from two other themes, and "Mass update user details" absorbed one recurring-task request. A stricter threshold (zero wrong merges on the dev sets) was tested; on the main set it split more asks without fixing the "Localised mobile app" merge, so the original setting stands.
- Synthetic data reuses a fixed set of phrasings, so these scores are an upper bound. Real feedback is messier. [`eval/real_sample/`](eval/real_sample/README.md) has the labelling guide, template and scorer for a hand-labelled sample of real feedback, including a check of how often two PMs agree (the realistic ceiling).

### Measuring success

The results above show the prototype works on synthetic data. In production, success means PMs spend less time triaging and trust what lands in their queue. Each metric below keeps what has been measured apart from what is proposed.

| Metric | Measured in this prototype | Production target | How it's measured in production |
|---|---|---|---|
| Classification accuracy | 97% of groups, 99.3% of requests (main set); 94–100% on dev sets | ≥ 90% of groups on real feedback, within 5 points of PM-to-PM agreement | Monthly: score 100–150 hand-labelled real records with [`eval/score_real.py`](eval/real_sample/README.md) |
| Time saved per PM | Not measured. Baseline assumption: ~2 min to read, group and route each request by hand, so ~10 PM-hours per 300 requests | ≥ 70% less triage time per cycle | Pilot: PMs log triage time for two cycles before and two after |
| Human override rate | 1 of 33 groups needs a product-line fix (3%) | ≤ 10% of groups per cycle, trending down | Edit Log: overrides ÷ groups, per cycle and product line |
| Cost per feedback item | Rules: near zero (300 requests in under 1 second on a laptop). LLM option: ~47 input and ~3 output tokens per request, estimated from the real prompts | ≤ $0.01 per item, all-in | Provider billing ÷ items processed, per month |

- **Override rate needs a guardrail.** A low rate can mean PMs stopped checking, so it is read alongside the monthly accuracy sample, not on its own.
- **Cost estimate:** 33 group calls ≈ 14,000 input + 1,000 output tokens per 300 requests. At an example price of $3 / $15 per million input / output tokens, that is about $0.0002 per request. Real call transcripts are longer, so the target leaves headroom.

Full definitions, formulas and decision rules are in [PRD §5](docs/PRD.md#5-success-metrics).

## Limitations

- **Prototype on synthetic data.** All companies, people and product lines are fictional. Synthetic data reuses a fixed set of phrasings, so the scores above are an upper bound.
- **Grouping misses its own target.** Two of 33 groups (6%) contain a wrong merge, against a PRD target of ≤ 5%.
- **Time saved is not measured.** The ~10 PM-hours per 300 requests figure is a stated assumption, not an observation.
- **The LLM option is built but not scored.** It must beat the rules baseline on the same answer key before it replaces them.
- **No real connectors yet.** Intake form, call transcripts, NPS tool and Jira are simulated; Jira sync is a deterministic mock.

## Next decision

**Score the LLM option against the rules baseline, then on a labelled sample of real feedback.** That decides whether the LLM replaces the rules, and the real-feedback score tests whether the synthetic results hold.

After that:
1. Real connectors: intake form, call transcripts, NPS tool, Jira API
2. Notify CSMs when their customer's ask is committed or shipped
3. Prioritization inputs per group: ARR at stake, segment mix, renewal dates

## Technical documentation

### How it works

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
| Edit Log | Every PM edit, logged the first run it appears |

### Run it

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

# 3. Build the workbook → output/signal_desk.xlsx (keeps PM edits from the last build)
python build_workbook.py            # add --fresh to start without previous edits

# 4. Run the tests (23 tests, including a LibreOffice recalculation check)
python -m pytest -q
```

### LLM option

The offline rules are the baseline. The same stages can use any chat-completions-compatible LLM, scored by the same eval:

```bash
export LLM_BASE_URL=https://<provider>/v1   # serves POST /chat/completions
export LLM_API_KEY=...
export LLM_MODEL=<model name>

python -m signal_desk.pipeline --classifier llm
python -m eval.evaluate --classifier llm     # writes output/eval_results_llm.json
```

- The LLM classifies each group against the product-line scopes and reads records the per-source parser can't.
- A malformed answer falls back to the rules for that group, so a bad response never blocks a run.
- Not yet scored: this prototype runs offline. The LLM must beat the rules baseline on the same answer key before it replaces them.

### Repo structure

```
data/
  generate_dataset.py   synthetic requests, companies, product lines, answer key
  pm_roster.csv         PMs and leads per product line
signal_desk/
  normalize.py          stage 2: extract request, quote and context per source
  group.py              stage 3: TF-IDF + agglomerative clustering
  classify.py           stage 4: product-line rules with confidence
  jira_mock.py          stage 6: deterministic mock Jira sync
  edits.py              keeps PM edits across re-runs; Edit Log
  llm.py                optional LLM classification and extraction
  pipeline.py           runs stages 2–6
eval/
  evaluate.py           grouping and classification metrics vs the answer key
  score_real.py         scores a hand-labelled sample of real feedback
  real_sample/          labelling guide and template
tests/                  pipeline, eval gates, PM edits, LLM fallback, workbook
build_workbook.py       builds the workbook (stages 5 and 7 are Excel formulas)
docs/PRD.md             product requirements
output/                 workbook and results
```

---

Built by **Lakshmi Prasanna**, Senior Product Manager · [Portfolio](https://lakshmiprasanna93.github.io) · [LinkedIn](https://www.linkedin.com/in/lakshmi-prasanna-33449879/) · [GitHub](https://github.com/LakshmiPrasanna93)
