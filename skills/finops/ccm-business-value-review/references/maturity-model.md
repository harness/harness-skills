# FinOps Maturity Model

Score each of the 7 dimensions **1 (Crawl)**, **2 (Walk)**, or **3 (Run)** using only evidence gathered in Phase 1 of [SKILL.md](../SKILL.md). Fractions such as 2.5 are allowed. Do not force a score when the backing data is missing: mark the dimension **N/A** and say why (tool error, module not licensed, or an unmeasurable query).

| Dimension | Group | 1 - Crawl | 2 - Walk | 3 - Run |
| :-- | :-- | :-- | :-- | :-- |
| visibility | Inform | Perspectives only, no categories | Cost categories deployed (at least 1 mapping) | All business units have perspectives and categories, 4+ clouds |
| allocation | Inform | Allocated below 50% | Allocated 50 to 79% | Allocated 80% or more |
| tooling | Inform | Manual or spreadsheet reporting | Some dashboards and API use | Fully automated dashboards, no spreadsheets |
| commitment_strategy | Optimize | Commitment Orchestrator enabled, EC2 coverage below 50% | EC2 50 to 89% covered | EC2 90% or more covered, utilization above 80% (EC2 data only; RDS and ElastiCache are not measurable here) |
| anomaly_detection | Optimize | Budgets exist, no anomaly rules | Anomaly detection enabled, alerts firing | Active rules and a response process, zero unreviewed anomalies |
| optimization | Optimize | Recommendations exist, none actioned | Some recommendations actioned or AutoStopping piloted | Continuous optimization, over 50% of recommendations actioned |
| accountability | Operate | No chargeback | Partial chargeback | Cost per business unit or product with active chargeback |

`tooling` and `accountability` are rarely measurable from CCM data alone. Score them from evidence you have (for example dashboards or budgets per business unit); if there is none, mark them N/A rather than guessing.

## Rules for N/A

- **allocation:** if Step 3 reported "data unavailable" (cost category group-by did not resolve, no rows, or no Unattributed row), score N/A. Do not conflate "could not measure" with "0% allocated".
- **anomaly_detection:** if "0 active anomalies" could not be confirmed (see the zero-active rule in the skill), score N/A.
- **commitment_strategy:** if commitment calls returned an auth or licensing error or no data, score N/A.
- The same applies to any dimension whose only signal was an unmeasurable or failed query.

## Averages

- **Inform:** visibility, allocation, tooling.
- **Optimize:** commitment_strategy, anomaly_detection, optimization.
- **Operate:** accountability.

Group average is the mean of its scored dimensions. Overall score is the mean of the group averages that have at least one scored dimension. Exclude N/A dimensions from every mean rather than counting them as 0, and note in the report which were excluded.

Overall label: 2.5 or higher is **Run**, 1.5 or higher is **Walk**, below 1.5 is **Crawl**.
