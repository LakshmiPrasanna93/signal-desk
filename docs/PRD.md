# PRD — Signal Desk

| | |
|---|---|
| **Author** | Lakshmi Prasanna |
| **Status** | Prototype complete (offline, synthetic data); LLM option built, not yet scored |
| **Last updated** | December 2026 |
| **Type** | Internal tool · cross-functional (Customer Success, Product, Program Management) |

---

## 1. Summary

Customer requests reach the product org through several channels: a CSM-filled intake form, recorded customer calls, and NPS survey comments. Today they are pulled into one spreadsheet and grouped, classified and routed by hand. Signal Desk automates that pipeline: it groups similar requests, counts how many customers are asking, keeps the customer's own words, maps each group to a product line, routes it to that line's lead, tracks the linked Jira ticket, and gives program management a quarter-by-quarter view of which customer asks are committed for delivery.

The output stays in Excel, one tab per stage, because that is where the people involved already work.

## 2. Problem

| Symptom | Impact |
|---|---|
| Requests arrive from 3+ sources in different formats | Someone has to read and re-type each one into a shared sheet |
| Grouping similar requests is manual and inconsistent | The same ask is split across rows, so demand is undercounted and real priorities are hidden |
| The customer's own words and the source get lost in consolidation | Leads prioritize from a one-line summary with no evidence |
| Classification to a product line depends on who does it | Requests land with the wrong team or sit unowned |
| No link from customer ask → Jira ticket → delivery quarter | Program management cannot answer "which customer asks ship this quarter or next?" |

**Problem statement:** Product leads and program management cannot see, with evidence, how many customers are asking for what, who owns it, and when it will ship, because consolidation and triage are manual and the trail breaks between feedback and delivery.

## 3. Users and jobs to be done

| User | Job to be done | Access |
|---|---|---|
| **CSM** | Log what my customers ask for once, and trust it reaches the right team | Submits via source systems; views the workbook |
| **Product line lead / PM** | See every ask for my area, how many customers want it, and in their words; fix wrong classifications; hand work to the right PM | **Edit** (PMs only) |
| **Program management** | Know which customer asks are committed in the current and next quarter, and track their delivery status | View |
| **Leadership** | Understand top customer demand by product line | View |

## 4. Goals and non-goals

**Goals**
1. Turn raw multi-source requests into de-duplicated groups with customer counts and evidence, without manual consolidation.
2. Classify every group to a product line and route it to an owner automatically.
3. Let PMs (and only PMs) correct the classification or reassign the owner, with the change flowing to every downstream view.
4. Keep each group linked to its Jira ticket and refresh status periodically.
5. Give program management a current-quarter and next-quarter view of committed customer asks.

**Non-goals (this release)**
- A web dashboard. Excel is the interface.
- A human review gate before grouping or classification. PMs correct after the fact instead.
- Automated notifications back to CSMs when an ask moves forward.
- Prioritization scoring (e.g. ARR-weighted). The workbook shows the inputs; leads decide.
- Live connectors to recording tools, survey tools or Jira. The prototype uses synthetic data and a mock Jira sync.

## 5. Success metrics

Two kinds of numbers, kept apart: **5.1** is what the prototype has actually scored on synthetic data with a hidden answer key. **5.2** is how success would be measured once real feedback flows through it. Nothing in 5.2 has been measured yet.

### 5.1 Evaluated now (prototype, synthetic data)

| Metric | Target | Result (main set) | Dev sets (seed 7 / seed 11) |
|---|---|---|---|
| Product-line classification accuracy (groups) | ≥ 90% | 97% (32 of 33) | 94% / 100% |
| Product-line classification accuracy (requests) | — | 99.3% | 98.7% / 100% |
| Wrong merges (groups mixing two different asks) | ≤ 5% of groups | 2 of 33 (6%), just misses target | 1 / 0 |
| Grouping homogeneity | ≥ 0.95 | 0.987 | 0.995 / 1.000 |
| Requests that reach an owner without manual routing | 100% | 100% | 100% / 100% |
| Groups that would need a PM product-line override | — | 1 of 33 (3%) | — |
| Rules pipeline runtime, 300 requests | — | Under 1 second on a laptop | — |
| LLM tokens per request (estimated from the real prompts; LLM not yet scored) | — | ~47 input, ~3 output | — |

Synthetic data reuses a fixed set of phrasings, so these are an upper bound (see §10).

### 5.2 Proposed for production

| Metric | Definition | Baseline | Target | Source and cadence |
|---|---|---|---|---|
| **Classification accuracy** | Share of groups whose final product line matches a PM-labelled answer | Set by the first real sample; ceiling = how often two PMs agree | ≥ 90% of groups, and within 5 points of PM-to-PM agreement | 100–150 hand-labelled real records per month, scored with `eval/score_real.py` |
| **Time saved per PM** | Manual triage minutes per cycle minus Signal Desk triage minutes per cycle (reviewing groups, fixing, linking Jira) | Assumption, not measured: ~2 min per request by hand, so ~10 PM-hours per 300 requests | ≥ 70% less triage time per cycle | Pilot: PMs log triage time for two cycles before and two after rollout |
| **Human override rate** | Product-line overrides ÷ groups, per cycle and per product line (reassignments tracked separately) | 3% in the prototype | ≤ 10% of groups per cycle, trending down | Edit Log, every run |
| **Cost per feedback item** | (input tokens × input price + output tokens × output price + infrastructure) ÷ items processed | Rules: near zero. LLM: ~$0.0002 per item at an example price of $3 / $15 per million input / output tokens | ≤ $0.01 per item, all-in | Provider billing ÷ items processed, monthly |
| Time from request received to owner assigned | Hours from the source timestamp to the owner column filled | Days to weeks today (manual) | < 1 day | Workbook timestamps, every run |

**Cost working (LLM option).** One classification call per group. On the main set, 33 calls ≈ 14,000 input tokens and ~1,000 output tokens for 300 requests (token counts estimated at ~4 characters per token from the actual prompts). At the example price above, that is about $0.06 per run. Extraction calls only run for records the parser can't read, which was none on synthetic data. Real call transcripts are longer, so the target leaves 50× headroom; group text is capped at 6,000 characters per call.

**How to read them together**
- **Override rate is the main live quality signal**, because PMs fix classifications in their own queue. A rising rate means the classifier is drifting or product-line scopes have changed.
- **A low override rate is not enough on its own.** It can also mean PMs stopped checking. It is read alongside the monthly accuracy sample: if accuracy drops while overrides stay flat, review adoption before the model.
- **Time saved must not come from skipped review.** If triage time falls but override rate and accuracy both drop, the time saving is not real.
- **The LLM option replaces the rules only if** it beats them on accuracy on the same answer key and the real sample, at a cost per item inside the target.

## 6. Solution overview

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

| Stage | Input | Output | Automated | PM can edit |
|---|---|---|---|---|
| 1 Raw intake | Source systems | One row per raw record, as received | Pull | — |
| 2 Normalize | Raw text | Request, customer quote, context, NPS score | Extraction | Notes |
| 3 Group | Normalized requests | Groups: # requests, # unique customers, companies, requesters, sources, anecdotes, first/last seen | Clustering | Notes |
| 4 Classify | Groups | Suggested product line, confidence, runner-up, reason | Classifier | **Product line override** |
| 5 Route | Final product line | Product line lead → owner | Rules | **Reassign to any PM** |
| 6 Jira tracking | Owner + Jira | Jira ID, previous vs current status, target quarter, last synced | Periodic sync | **Jira ID**, notes |
| 7 Quarter view | Jira tracking | Groups and customers by product line × quarter; committed asks for current + next quarter | Formulas | — |

## 7. Functional requirements

**Intake and normalization**
- FR-1: Accept requests from at least three sources: product intake form (CSM-filled), call recordings, NPS comments.
- FR-2: For each raw record, extract the request, the customer's own words (quote), context (business impact, CSM follow-up or NPS score), company, requester and date.
- FR-3: Never drop a record. If extraction fails, keep the full text and flag it.

**Grouping**
- FR-4: Merge requests that describe the same need, across sources and wording.
- FR-5: Count **unique customers** per group, not raw requests, so one customer asking three times counts once.
- FR-6: For each group, show companies, requesters, a source mix, first and last seen dates, average NPS (where present), and up to three distinct customer quotes with attribution.
- FR-7: Prefer splitting over merging when uncertain. A wrong merge hides demand; an extra split is easy for a PM to spot.

**Classification and routing**
- FR-8: Assign every group a suggested product line with a confidence score, a runner-up, and the reason.
- FR-9: A PM can override the product line from a dropdown of valid product lines. The final product line is the override if present, otherwise the suggestion.
- FR-10: Route each group to the final product line's lead.
- FR-11: A PM can reassign the owner to any PM, in any product line team. The owner is the reassignment if present, otherwise the lead.

**Jira tracking**
- FR-12: A PM can link a Jira ticket to a group.
- FR-13: Refresh Jira status and target quarter on a schedule; show the previous and current status and flag what changed since the last sync.
- FR-14: Groups with no Jira ticket show as "Not picked up".

**Program management view**
- FR-15: Show groups and customer counts by product line × quarter (current, next, later, backlog, not picked up).
- FR-16: List every customer ask committed in the current and next quarter, with owner, Jira ID, status and customer counts.
- FR-17: All views reflect PM edits automatically (override → final product line → owner → Jira tracking → quarter view).

**Keeping PM edits**
- FR-18: When the pipeline re-runs, carry every PM edit (override, reassignment, Jira ID, notes) to the matching group, matched by the requests it contains, not by group ID.
- FR-19: Log each PM edit the first time a run sees it (date, group, field, from → to). If an edit's group no longer exists, flag it "Needs review" rather than dropping it.

## 8. Permissions

| Role | Excel access | Can do |
|---|---|---|
| PM (incl. product line leads) | **Editor** | Override product line, reassign owner, link Jira ID, add notes |
| CSM, program management, leadership, others | **Commenter** or **viewer** | View, filter, comment |

- Access is set when the workbook is shared. No extra locking inside the file.
- PM-editable columns are marked yellow so editors know where to work.
- **Edit log:** the workbook logs each PM edit (when, group, field, old → new value). Excel does not record who typed a value, so "who" comes from the file's version history. The log also gives a labelled set of corrections for improving the classifier.

## 9. Key decisions and trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| **Excel, one tab per stage, no dashboard** | It is where CSMs, PMs and program management already work; each stage stays inspectable | Less interactive; formula-driven views have limits |
| **No review gate; PMs correct after** | A gate before every group slows triage and nobody owns it; owners are best placed to spot misfits in their own queue | Errors are visible until a PM fixes them |
| **Precision over recall in grouping** | Wrongly merged asks hide demand and mislead prioritization | Some asks appear as 2 groups (7 splits on the main set) |
| **Offline prototype: TF-IDF clustering + keyword rules** | Runs anywhere, deterministic, and gives a baseline any LLM version must beat | Depends on vocabulary; real feedback is messier than synthetic data |
| **Unique customers, not request volume** | One loud customer shouldn't look like broad demand | Needs reliable company names at intake |
| **Classifier confidence is shown, not used to block** | Gives PMs a hint where to look | Confidence is not calibrated: the one main-set error was 80% confident |

## 10. Evaluation

- **Ground truth:** the synthetic generator writes a hidden answer key (true theme and product line per request) that the pipeline never sees.
- **No tuning on the test set:** the grouping threshold was tuned on two separate dev sets (seeds 7 and 11), then run once on the main set (seed 42).
- **Metrics:** adjusted Rand index, homogeneity (wrong merges), completeness (splits), classification accuracy at group and request level, confusion matrix.

| Set | Groups / true themes | ARI | Homogeneity | Completeness | Wrong merges | Class. accuracy (groups) |
|---|---|---|---|---|---|---|
| Main (seed 42) | 33 / 29 | 0.982 | 0.987 | 0.979 | 2 | 97% |
| Dev (seed 7) | 32 / 29 | 0.994 | 0.995 | 0.986 | 1 | 94% |
| Dev (seed 11) | 33 / 28 | 0.998 | 1.000 | 0.989 | 0 | 100% |

**Caveat:** synthetic data reuses a fixed set of phrasings per theme, so these numbers are an upper bound. The next step is a hand-labelled sample of 100–150 real, anonymized records. The harness for this is built (`eval/real_sample/`): a labelling guide, a template, and a scorer that also measures how often two PMs agree on the product line, which is the realistic ceiling for the model.

**Threshold experiment:** a stricter grouping threshold (the loosest with zero wrong merges on both dev sets) was tested. On the main set it produced 38 groups, split 10 asks and did not fix the "Localised mobile app" merge, so the original dev-chosen setting stands.

**Regression gates:** the test suite fails if grouping homogeneity drops below 0.95 or product-line accuracy below 90% on any dataset (23 tests in total).

**Known errors on the main set**
- "Mass update user details from a spreadsheet" classified as Workflow (should be Admin) — "template" and "mass" pulled it toward bulk actions. This is the case the PM override exists for.
- "Localised mobile app" absorbed a few offline-mode and accessibility requests — they share mobile vocabulary.

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Real feedback is noisier than synthetic data, so grouping quality drops | Replace TF-IDF with embeddings or LLM extraction; re-run the eval on a labelled real sample before rollout |
| Confidence scores give false comfort | Treat confidence as a hint only; track PM override rate as the real quality signal |
| Product-line scopes change after a reorg | Product lines and leads live in one tab; classifier keywords or prompts are versioned with them |
| Company names differ across sources ("Northwind" vs "Northwind Logistics") | Normalize to the CRM account ID at intake |
| PM edits are lost when the pipeline re-runs | Edits are carried to the matching group on every run and logged; edits whose group disappears are flagged for review |
| Customer quotes contain personal data | Keep the workbook internal; strip contact details before sharing outside Customer Success and Product |

## 12. Roadmap

1. **Score the LLM option** — built behind the existing interfaces (any chat-completions-compatible provider), with fallback to the rules on a malformed answer. Next: score it against the rules baseline on the same answer key, then on the real-feedback sample.
2. **Real connectors** — intake form, call-recording transcripts, NPS tool, and the Jira API for a scheduled sync.
3. **CSM closed loop** — notify the CSM when their customer's ask is committed or shipped.
4. **Prioritization inputs** — ARR at stake, segment mix and renewal dates per group.

**Done since the first version:** PM edits persist across runs with an edit log; real-feedback eval harness; LLM option; regression test suite; group titles and lead quotes chosen to represent the whole group.

## 13. Open questions

- Should the quarter view count a customer once per quarter, rather than once per group?
- Who owns the product-line taxonomy when scopes overlap (e.g. Slack alerts: Workflow or Integrations)?
- How often should the Jira sync run — daily or weekly?
