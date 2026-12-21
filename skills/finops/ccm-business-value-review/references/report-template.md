# BVR Report Template

Output a single markdown document with this structure. Use only data from [SKILL.md](../SKILL.md) Phase 1 and the scores from [maturity-model.md](maturity-model.md). State the review window (exact dates) near the top.

## Frontmatter (cover)

```yaml
---
title: Business Value Review
subtitle: <period> Cloud FinOps Review
customer: <customer>
date: <today>
author: Harness CCM FinOps Agent
classification: Confidential
---
```

## I. Executive Summary and FinOps Maturity

- A metrics summary: total cloud spend and quarter-over-quarter trend, realized savings run-rate and its annualized value, and the overall maturity score with label.
- A maturity table: dimension, score, stage, evidence. Include N/A rows with the reason.
- The required maturity visual (see Diagrams).

## II. CCM Module Deep Dive

One subsection each, using a Metric / Benchmark / Current table:

1. **Cost Visibility and Allocation:** perspectives count, cost categories, allocation %, 12-month trend, total spend and forecast for the window, budget status.
2. **Commitment Orchestration:** EC2 coverage and RI / savings plan utilization, realized savings. RDS and ElastiCache only as qualitative expansion notes, with no fabricated figures.
3. **Recommendations and Optimization:** open recommendations count and monthly and annualized savings (from the stats call), top opportunities with per-item savings, applied savings.
4. **Anomaly Detection:** active anomalies with the top by anomalous spend, reported separately from the all-status summary total.
5. **Cost Allocation and Accountability:** chargeback coverage.

Mark AutoStopping savings and Asset Governance savings "not gathered here; pull from the Harness CCM UI" if they were not collected.

## II.X Cross-Cutting Insights

4 to 8 quantified findings that connect at least 2 modules (for example anomalies versus tag hygiene, AI-tooling growth versus commitment coverage, low utilization versus new-purchase risk). Every number must trace to a call.

## III. Expansion Signals and Action Plan

Observed gaps mapped to Harness modules the customer could expand into.

## IV. Prioritized Recommendations Matrix

One deduplicated, ranked table. Columns: Action, Source, Why, Owner, $ Impact (annualized), Effort (S/M/L), Time-to-impact, Risk, Validation. Follow it with a **Quick Wins (Top 5)** list and a **Strategic Bets** list.

- Each `$ Impact` must equal a single savings figure returned by a tool, or an exact sum of specific figures that you list. Otherwise write **Qualitative** instead of a number.
- Rank by annualized dollar impact.

## Diagrams

Four visuals are required unless the mode is `tables`. Each sits next to, never instead of, its supporting data table. Use only gathered data; if a diagram's data is unavailable, replace it with a one-line note naming the missing source.

**Mode `tables`:** emit no Mermaid. Present each visual as a plain markdown data table.

**Mode `auto`:** use only `pie` and `xychart-beta` (bar or line). Do not use `radar-beta`; show maturity as an `xychart-beta` bar of the scores.

**Mode `mermaid` (default):** `radar-beta` is allowed for the maturity chart (needs Mermaid 11.6 or later; the keyword is `radar-beta`, not `radar`). If the person says a diagram did not render, re-emit it as a plain table and switch to tables only for the rest of the report.

The four visuals:

1. **FinOps maturity (Section I):** the dimension scores (0 to 3), omitting N/A dimensions. Radar skeleton (replace every placeholder with a computed score):

````
```mermaid
radar-beta
  title FinOps Maturity (0-3)
  axis vis["Visibility"], alloc["Allocation"], tool["Tooling"], comm["Commitment"], anom["Anomaly"], opt["Optimization"], acct["Accountability"]
  curve current{<vis>,<alloc>,<tool>,<comm>,<anom>,<opt>,<acct>}
  max 3
  min 0
```
````

   Drop the axis and value for any N/A dimension. If the client cannot render it, use an `xychart-beta` bar of the same scores.
2. **12-month spend trend (Section II.1):** an `xychart-beta` line of monthly total cloud spend, from `cost_timeseries`.
3. **Cost breakdown by top dimension (Section II.1):** an `xychart-beta` bar of the top 8 or so buckets (business unit, service, or product) from `cost_breakdown`.
4. **Savings composition (Section II.3):** a `pie` of realized plus open savings by source (commitments, recommendations, and any other gathered stream).

Mermaid authoring rules: keep axis and slice labels short (about 15 characters at most, no line breaks); quote labels that contain spaces or special characters; never put raw `$`, `%`, `(` or `,` inside an unquoted label; show currency in the surrounding table, not inside the diagram.
