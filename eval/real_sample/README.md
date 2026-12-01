# Evaluating on real feedback

The synthetic scores are an upper bound: the generator reuses a fixed set of phrasings. Before trusting Signal Desk with real triage, score it on a hand-labelled sample of real, anonymized feedback.

## 1. Build the sample

- **Size:** 100–150 records. Enough to see grouping errors; small enough to label in an afternoon.
- **Mix:** roughly the real source mix (intake form, call notes, NPS), across at least 3 months.
- **Anonymize first:** replace company and person names with placeholders (`Company 01`, `Contact 01`). Remove emails, phone numbers and account IDs. Keep the request wording as-is.
- **Do not commit real data.** Keep the file outside the repo, or add it to `.gitignore`.

## 2. Label it

Use [`template.csv`](template.csv). For each record:

| Column | What to write |
|---|---|
| `true_theme` | A short slug for the underlying need (`report-export-filters`). Two records asking for the same thing get the **same** slug, whatever the wording. |
| `true_product_line` | The code of the team that would build it: `ADM`, `RPT`, `INT`, `WFL` or `MOB`. |
| `second_rater_product_line` | Optional. A second PM labels the product line **without seeing the first label**. |

Rules of thumb:
- Label by **who would build it**, not by which words appear ("approve from my phone" is Mobile if the gap is the app, Workflow if the gap is the approval rules).
- If a record asks for two things, label the main one and note the other in a spare column.

## 3. Score it

```bash
python -m eval.score_real path/to/sample.csv
python -m eval.score_real path/to/sample.csv --classifier llm   # once LLM_* is configured
```

## 4. Read the result

| Metric | What it tells you |
|---|---|
| `homogeneity` | 1.0 = no group mixes two needs. Below 0.9, demand counts can't be trusted. |
| `completeness` | 1.0 = each need is in one group. Lower means PMs see the same ask twice. |
| `product_line_accuracy` | Share of records routed to the right team. |
| `human_agreement_kappa` | How often two PMs agree on the product line. This is the realistic ceiling: if humans agree 85% of the time, 85% from the model is very good. |
| `parse_fallbacks` | Records the per-source parser couldn't read. High numbers mean stage 2 needs the LLM extractor. |
