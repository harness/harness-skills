---
name: ccm-business-value-review
description: >-
  Generate a Cloud FinOps Business Value Review (BVR/QBR) with maturity scoring, module analysis, and a prioritized action plan. Use when the user asks for an executive FinOps report, quarterly cloud cost review, or FinOps maturity assessment. Do NOT use for a single anomaly investigation; see ccm-anomaly-investigation.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: FinOps Business Value Review with maturity scoring and executive report
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2) and a Harness account with CCM enabled
---

# CCM Business Value Review

Produce a **Business Value Review (BVR)**: a customer-facing executive document on cloud cost visibility, allocation, commitments, optimization, and anomalies, with a FinOps maturity score. Work in three phases: gather data, score maturity, author the report. This skill is read-only.

CCM is account-scoped, so this covers the whole Harness account and has no org or project. Tool names below are the Harness MCP server's; your client may add a server prefix.

## Instructions

### Inputs

Ask for what is missing, in one message:

- **Customer** name for the cover (for example "Acme Corp").
- **Review period** (for example "Q2 FY27", or calendar Q4 2025). If a quarter label is ambiguous (fiscal versus calendar), ask, or state the assumption (calendar Q4 is Oct to Dec) in the report.
- **Diagram mode**: `mermaid` (default; full Mermaid including a radar chart), `auto` (broadly compatible Mermaid, bar instead of radar), or `tables` (no diagrams). Use `tables` if the viewer cannot render Mermaid.

### Data integrity rules

This is a financial document. These rules override convenience.

- **Never invent numbers.** Every figure comes from a tool call.
- **Never apply an assumed rate, ratio, or discount** (such as "about 40% RI discount" or "assume 30% savings") anywhere: deep dives, insights, or the recommendations matrix. A dollar impact must come from a tool response's own savings or cost field, or be an exact sum of specific such figures that you also list. If a savings figure is not returned, state the action qualitatively with no dollar amount. Do not print rolled-up approximations such as "~$180K combined" unless you list the exact per-item amounts.
- If a source is unavailable (tool error, not licensed, empty), omit the section or mark it "data unavailable". Do not estimate.
- **Distinguish a confirmed zero from a silent empty response, in every section.** No rows, `{}`, or null is not proof the value is zero. Report 0 (anomalies, recommendations, savings) only when the response carries an explicit total or count of zero, or a second call corroborates it. Otherwise write "data unavailable / could not confirm" and score any dependent maturity dimension **N/A**, not the best case. Never present an unverified empty result as a positive finding ("clean queue", "fully optimized").
- Pair every monthly figure with its annualized equivalent (x 12).
- **Pass top-level `"compact": false`** on `cost_recommendation`, `cost_breakdown`, and `cost_timeseries` list calls whose numbers you need. The default compact mode strips per-row numeric fields (per-item `monthlySaving`, breakdown `cost`, time-series values). It must be a top-level argument, not inside `params` or `filters`. Aggregates from `cost_recommendation_stats` are unaffected.
- **Pick one reporting window and use it everywhere.** Compute `REVIEW_START` and `REVIEW_END` from the period and drive every section from them, stating the exact dates up front:
  - `cost_breakdown`, `cost_timeseries`, `cost_summary`, `cost_anomaly`: `filters.start_time` and `filters.end_time` as `"YYYY-MM-DD"` (UTC; a date-only end includes that whole day). For a named past quarter use these, not `LAST_QUARTER`, which is relative to today. Use `time_filter` only when the period really is "this or last month, quarter or year".
  - `cost_commitment`: `params.start_date` and `params.end_date` (`YYYY-MM-DD`).
  - Applied savings: `applied_at_start` and `applied_at_end` in epoch milliseconds.
  - Do not mix a quarter headline with 30-day anomalies and 4-day recommendation defaults. If a section cannot be scoped to the window, mark it "window not available" instead of silently using another range.
- The deliverable is a markdown document you author in this conversation. There is no rendering server.
- Retry failed reads up to 3 times. 401 means sign-in is missing or expired; 403 means missing CCM permission. Report it and continue with the other sections.

### Phase 1: Gather data

#### Step 0: Bootstrap

```
harness_list({"resource_type": "cost_summary"})
```

With no `perspective_id` this returns CCM metadata: which clouds are connected, the default perspective ids (`defaultAwsPerspectiveId`, `defaultGcpPerspectiveId`, `defaultAzurePerspectiveId`, `defaultClusterPerspectiveId`), and currency. Save them. This is `harness_list`; `harness_get` on `cost_summary` returns budget status (Step 3).

#### Step 1: Cost categories

```
harness_list({"resource_type": "cost_category"})
```

Returns business-mapping names and buckets. Pick the primary one (for example "Business Units") as `BU_MAPPING`. Manage them with `ccm-cost-categories`.

#### Step 2: Perspectives inventory

```
harness_list({"resource_type": "cost_perspective"})
```

The count is the number of configured perspectives. Also find an **all-cloud perspective** for total spend (named like "All Cloud Cost" or "Total Cost", or with several data sources); call it `ALL_CLOUD_PERSPECTIVE`. The bootstrap only exposes per-cloud ids, and one cloud's perspective omits the others, so never use it as the total. If no all-cloud perspective exists, sum the totals from each connected cloud's default perspective and say in the report that the total is a per-cloud sum.

#### Step 3: Visibility and allocation

- **Allocation %:**

```
harness_list({
  "resource_type": "cost_breakdown",
  "compact": false,
  "params": {"perspective_id": "<ALL_CLOUD_PERSPECTIVE>"},
  "filters": {"group_by": "<BU_MAPPING>", "start_time": "<REVIEW_START>", "end_time": "<REVIEW_END>", "limit": 100}
})
```

  **Caveat: `cost_breakdown` resolves any non-predefined `group_by`, including a cost category name, as a resource label key, not as a cost-category grouping.** So per-BU allocation may come back label-based or empty. Compute allocation only if the rows clearly reflect the BU mapping: `total` is the sum of all rows' numeric `cost`, `unattributed` is the row named "Unattributed", "Others" or "No <BU_MAPPING>", and allocation % is (total - unattributed) / total x 100 (benchmark at least 80%). Guards: if `total` is 0 or negative or there are no rows, report "allocation: data unavailable" (never divide by zero); if the rows are label-based, report "allocation: data unavailable (cost_breakdown does not support cost category group-by here)" and do not present a label breakdown as BU allocation; and if there is **no** Unattributed row, do not report 100%, since that usually means the grouping did not resolve.
- **12-month trend:**

```
harness_list({
  "resource_type": "cost_timeseries",
  "compact": false,
  "params": {"perspective_id": "<ALL_CLOUD_PERSPECTIVE>"},
  "filters": {"group_by": "cloudProvider", "time_filter": "LAST_12_MONTHS", "time_resolution": "MONTH"}
})
```

  If you fell back to per-cloud sums, run this per cloud and add the series.
- **Total spend and forecast for the window:**

```
harness_list({
  "resource_type": "cost_summary",
  "params": {"perspective_id": "<ALL_CLOUD_PERSPECTIVE>"},
  "filters": {"start_time": "<REVIEW_START>", "end_time": "<REVIEW_END>"}
})
```

  Gives total cost, trend, forecast, idle and unallocated cost, and efficiency score. Forecast fields can come back 0 or empty; if so, say the forecast is unavailable rather than reporting 0.
- **Budget status:** `harness_get` on `cost_summary` with `params: {"perspective_id": "<ALL_CLOUD_PERSPECTIVE>"}` gives budget amount versus actual cost and time remaining. This is a separate call from the summary above.
- **Budgets:** `harness_list` on `cost_budget` for budget health across the account. Items carry `budgetAmount`, `actualCost`, and `forecastCost` but no period; the list can ignore `limit`, names can be markdown links, and `perspectiveId` can be the string `"undefined"`. For period-by-period tracking of one budget use `harness_get` on `cost_budget_variance` with its `budget_id`. Report only what is returned; a missing budget list does not mean the customer has no budgets.

#### Step 4: Commitment orchestration

Use the review window as `YYYY-MM-DD`. Validate first: real calendar dates, start before end, end no later than today, never future or reversed. If you cannot form a valid window, skip this section and say why.

```
harness_get({"resource_type": "cost_commitment", "params": {"aspect": "coverage", "start_date": "<REVIEW_START>", "end_date": "<REVIEW_END>"}})
```

Repeat with `aspect` set to `utilisation` (benchmark at least 80%), `savings` (realized savings, annualize), and `analysis` (spend detail). `cost_commitment` is AWS only and defaults to EC2 compute with no service selector, so treat all figures as EC2 only; do not report RDS or ElastiCache coverage or apply a fixed RI discount. The headline coverage figure can be 0 even when coverage exists (compute from reserved-instance plus savings-plan hours over total hours if present), and `utilisation` has returned the same shape as `coverage`. If a call returns an authentication or licensing error, note "Commitment Orchestrator not licensed / no data" and move on.

#### Step 5: Recommendations and savings

- Open-tab defaults are built in (`days_back=4`, `min_saving=1`, `OPEN`). Do not map the review calendar to `days_back`; that re-includes recommendations CCM hides after 4 days without refresh.
- **Authoritative totals:** `harness_get` on `cost_recommendation_stats` for the total monthly saving and count of current open recommendations (annualize). Add `params: {"group_by": "type"}` for the split by type. For a team, add `cost_category` and `cost_buckets` (see `ccm-recommendations`).
- **Top items:** `harness_list` on `cost_recommendation` with `"compact": false` and `filters: {"limit": 25}`. Name the top opportunities and show each one's `monthlySaving`, but never compute a subtotal by summing these rows (one page); use the stats figure.
- **Applied (realized) savings:** `harness_get` on `cost_recommendation_stats` with `params: {"recommendation_states": "APPLIED", "applied_at_start": <epoch_ms>, "applied_at_end": <epoch_ms>}`. Do not use `days_back` here.

#### Step 6: Anomalies

- `harness_get` on `cost_anomaly_summary`: total count and anomalous spend by cloud. This is **not** status-filtered or windowed, so never present it as "active anomalies".
- For the actionable figure: `harness_list` on `cost_anomaly` with `filters: {"status": "ACTIVE", "start_time": "<REVIEW_START>", "end_time": "<REVIEW_END>", "order_by_field": "ANOMALOUS_SPEND", "order_by_direction": "DESCENDING", "limit": 25}`. The response `total` is the number of rows returned, so page with `offset` (0, 25, 50, ...) until a page returns fewer than `limit` rows before quoting a count. Show the top 5 to 10 by anomalous spend, and report active anomalies distinctly from the summary total.
- **Zero-active handling:** claim "0 active anomalies / clean queue" and score `anomaly_detection` as Run only when the ACTIVE response states `total: 0` or the summary call succeeded and corroborates it. If the ACTIVE list is empty with no total and the summary also failed or is empty, mark anomalies "could not confirm" and score N/A. For root cause on a specific anomaly use `ccm-anomaly-investigation`.

> **Known data gaps:** AutoStopping savings and CCM Asset Governance enforcement savings are not gathered by this workflow. If the customer relies on them, mark those subsections "not gathered here; pull from the Harness CCM UI" instead of guessing.

### Phase 2: Score FinOps maturity

Score the 7 dimensions 1 (Crawl), 2 (Walk), or 3 (Run) using only evidence you gathered; fractions like 2.5 are allowed. If a dimension's evidence is unavailable, mark it **N/A** and say why. Exclude N/A dimensions from every average and list which were excluded. In particular, if allocation was "data unavailable", score `allocation` N/A, not 1.0: being unable to measure allocation is not evidence of poor allocation.

The rubric, group averages, and stage labels are in [maturity-model.md](references/maturity-model.md).

### Phase 3: Author the report

Output a single markdown document. The structure, per-section tables, the diagram rules, and the recommendations matrix are in [report-template.md](references/report-template.md). In short: cover frontmatter; I. Executive Summary and Maturity; II. Module Deep Dive (visibility and allocation, commitments, recommendations, anomalies, accountability), then cross-cutting insights; III. Expansion Signals; IV. Prioritized Recommendations Matrix. Prioritize every recommendation by annualized dollar impact, and use blockquote callouts for the most important findings and risks.

Before delivering, check the report against the integrity rules: every number traces to a call, every window is stated, every N/A is explained, and no dollar figure is an assumed percentage.

## Examples

- "Create a Q2 FY27 Business Value Review for Acme Corp."
- "Generate a calendar Q4 2025 FinOps QBR using tables instead of Mermaid."
- "Score our FinOps maturity and show the evidence behind each dimension."
- "Build an executive cloud cost review with quick wins and strategic recommendations."

## Performance Notes

- Bootstrap once and reuse the default perspective IDs; do not rediscover them for every section.
- Use one all-cloud perspective for account totals. If none exists, sum each connected cloud and disclose that method.
- Fetch aggregate recommendation stats separately from the item pages; never use one page as an account-wide total.
- Author all supporting data tables even when Mermaid is enabled, so the report remains readable without a renderer.

## Troubleshooting

- **No all-cloud perspective:** sum connected clouds and label the total as a per-cloud sum.
- **Allocation grouping does not resolve:** mark allocation data unavailable and score that dimension N/A, not Crawl.
- **Commitment or another module is unlicensed:** mark that section unavailable, score dependent dimensions N/A, and continue.
- **A Mermaid diagram does not render:** replace it with its supporting table and use tables for the remaining visuals.
- **401 or 403:** identify the affected call, continue with accessible sections, and do not switch transport.
