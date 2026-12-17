---
name: ccm-anomaly-investigation
description: >-
  Investigate cloud cost anomalies to identify root causes, quantify impact, recommend remediation, and record anomaly feedback. Use when the user asks about unexpected spend, cost spikes, anomaly RCA, or whether an anomaly is expected. Do NOT use for general cost totals; see analyze-costs, or for optimization recommendations; see ccm-recommendations.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: Cost anomaly root-cause investigation, impact, remediation, and feedback
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2) and a Harness account with CCM enabled
---

# CCM Anomaly Investigation

Find recent cost anomalies, rank them by dollar impact, and for each one say when it happened, what spiked, how much it cost, the most likely cause, what to do, and whether it is still going. This skill reads data, and writes only anomaly feedback after an explicit yes.

CCM is account-scoped, so no org or project is needed. Tool names below are the Harness MCP server's; your client may add a server prefix.

Related skills: `analyze-costs` for overall spend and anomaly feeds, `ccm-recommendations` for savings to apply afterwards.

## Instructions

### Rules

- **Evidence over story.** Every figure comes from a tool response. Label causes as *confirmed* only when the data shows them (for example a single usage type that jumped); otherwise call them *likely* or *hypothesis* and say what would confirm them. Never invent a deployment, autoscaling event, or attack.
- An empty list is not proof there are no anomalies. Report "none" only when the response states a zero total, or the summary call (step 1) agrees. Otherwise say you could not confirm.
- `cost_anomaly` list returns one page. Its `total` is the number of rows returned, not the number of matching anomalies, so page with `offset` until a page returns fewer rows than `limit` before quoting a count.
- Use the same time window for every call about one anomaly, and name the exact dates.
- Retry failed reads up to 3 times. Never retry a feedback write without checking its current state first.
- 401 means sign-in is missing or expired; 403 means the credential lacks CCM permission. Report it and stop; do not switch transport.

### Step 1: Scope and summary

Ask for what is missing only: a time window (default last 30 days), a cloud or perspective if they want one, and a minimum size if the list is noisy. Do not ask for org or project.

Overall summary, for context (this aggregate is not status-filtered and has no time window, so it mixes active, ignored, resolved, and archived):

```
harness_get({"resource_type": "cost_anomaly_summary"})
```

Optional `params`: `min_amount`, `min_anomalous_spend`.

### Step 2: List and rank anomalies

```
harness_list({
  "resource_type": "cost_anomaly",
  "filters": {
    "status": "ACTIVE",
    "time_filter": "LAST_30_DAYS",
    "order_by_field": "ANOMALOUS_SPEND",
    "order_by_direction": "DESCENDING",
    "limit": 25
  }
})
```

| Filter | Values |
|--------|--------|
| `status` | `ACTIVE`, `IGNORED`, `ARCHIVED`, `RESOLVED` |
| `time_filter` | `LAST_7`, `LAST_30_DAYS`, `THIS_MONTH`, `LAST_MONTH`, `THIS_QUARTER`, `LAST_QUARTER`, `LAST_3_MONTHS`, `LAST_6_MONTHS`, `LAST_12_MONTHS`, `THIS_YEAR`, `LAST_YEAR` |
| `start_time`, `end_time` | Custom window: `"YYYY-MM-DD"` (UTC, whole end day included), ISO 8601, or epoch milliseconds. Overrides `time_filter`; send both |
| `order_by_field` | `ANOMALOUS_SPEND` (default), `TIME`, `ACTUAL_SPEND`; `order_by_direction` `ASCENDING` or `DESCENDING` |
| `min_amount`, `min_anomalous_spend` | Dollar thresholds on actual and anomalous spend |
| `anomaly_view` | `RESOURCE` (default) or `PERSPECTIVE` |
| `perspective_id` | Limit to one perspective |
| `search_text` | Match on name or resource |
| `limit`, `offset` | Paging; default limit 10 |

Anomaly rows seen in a live account carry `anomalousSpend`, `criticality`, `status`, `cloudProvider` and `resourceName`; there is no reliable owner field. Confirm field names against your own response.

Rank by dollar impact; flag anomalies that are still ongoing as urgent. If the user wants a specific cloud or team, pass the matching `perspective_id` (find it with `harness_list` on `cost_perspective`, see `ccm-views`).

Check whether similar anomalies were dismissed before:

```
harness_list({
  "resource_type": "cost_anomaly",
  "filters": {"status": "IGNORED", "time_filter": "LAST_3_MONTHS"}
})
```

Use a `start_time`/`end_time` window instead if you need a different period. Mention a prior ignore or "expected" verdict for a similar resource, since it changes the urgency.

### Step 3: Drill into each anomaly

For each of the top anomalies (start with the top 3 to 5 unless the user wants more), use its id from the list response:

Details (resource, expected versus actual cost, attributes):

```
harness_get({"resource_type": "cost_anomaly_drilldown", "resource_id": "<anomaly_id>"})
```

Contributing resources or services:

```
harness_list({"resource_type": "cost_anomaly_drilldown", "params": {"anomaly_id": "<anomaly_id>"}})
```

Cost time series around the anomaly (epoch milliseconds, covering a few days before the spike through today or the end of the anomaly):

```
harness_get({
  "resource_type": "cost_anomaly_drilldown",
  "resource_id": "<anomaly_id>",
  "params": {"start_time": <epoch_ms>, "end_time": <epoch_ms>}
})
```

Read the field names from the response; do not assume them.

### Step 4: Put the spike in context

Only if the drilldown does not already show which service or dimension drove the spike, check the broader trend on the relevant perspective. `cost_timeseries` and `cost_breakdown` are list operations and require a `perspective_id`; they cannot be called without one.

```
harness_list({
  "resource_type": "cost_timeseries",
  "params": {"perspective_id": "<perspective_id>"},
  "filters": {"group_by": "awsServicecode", "time_resolution": "DAY", "start_time": "<YYYY-MM-DD>", "end_time": "<YYYY-MM-DD>"}
})
harness_list({
  "resource_type": "cost_breakdown",
  "params": {"perspective_id": "<perspective_id>"},
  "filters": {"group_by": "awsServicecode", "start_time": "<YYYY-MM-DD>", "end_time": "<YYYY-MM-DD>"}
})
```

- `group_by` accepts only these predefined values, or any label key: `region`, `product`, `cloudProvider`, `none`, `awsServicecode`, `awsUsageaccountid`, `awspayeraccountid`, `awsInstancetype`, `awsUsageType`, `awsBillingEntity`, `awsLineItemType`, and `genAIModel`, `genAIProvider`, `genAIUsageType`, `genAIPrincipal`, `genAIPrincipalId`, `genAISubAccountId`, `genAISubProvider`. Anything else returns one `No <field>` bucket.
- Read dates from each point's `date` field (`YYYY-MM-DD`, UTC), never by converting the epoch `time`. Check the response `date_range` covers the days you are analysing.
- To explain what within a service grew, re-run `cost_breakdown` for the spike window grouped by `awsUsageType`, `awsInstancetype`, or `region`.
- If the default perspectives for the cloud (`AWS`, `GCP`, `Azure`, `Cluster`) are needed, find them with `harness_list` on `cost_perspective` using `filters: {"view_state": "COMPLETED", "view_type": "DEFAULT"}`.

### Step 5: Report

For each anomaly:

- **When:** start date, and end date or "ongoing".
- **What:** the resource or service that spiked.
- **How much:** expected versus actual, and the anomalous spend, in dollars with commas and two decimals. Add the extra monthly or annualized cost only if the anomaly is ongoing, and show how you derived it.
- **Likely cause:** what the data supports, marked confirmed, likely, or hypothesis (for example a usage type or instance type that jumped, a new region, a step change versus a gradual climb).
- **Remediation:** specific actions to stop it and stop it recurring (for example right-size or stop the resource, add a budget or alert, tag the owner). Check `ccm-recommendations` for an existing recommendation on the same resource.
- **Urgency:** ongoing or resolved, based on the latest time-series points.

Finish with a short table of all anomalies reviewed sorted by dollar impact, the window used, and any section you could not confirm. Note that cost data is unblended and excludes discounts, credits, refunds and taxes unless the perspective is configured otherwise.

### Step 6: Record feedback (only if asked)

Feedback changes the anomaly's recorded verdict, so only record it when the user states one. Confirm first, naming the anomaly, its resource, its dollar amount, and the verdict, then wait for an explicit yes:

```
harness_execute({
  "resource_type": "cost_anomaly",
  "action": "report_feedback",
  "params": {"anomaly_id": "<anomaly_id>", "feedback": "TRUE_ANOMALY"}
})
```

| Verdict | `feedback` |
|---------|------------|
| Real and unexpected | `TRUE_ANOMALY` |
| Real, but expected (planned load test, migration, launch) | `TRUE_EXPECTED_ANOMALY` |
| Not an anomaly | `FALSE_ANOMALY` |
| Undo a previous verdict | `NOT_RESPONDED` |

Do one anomaly per confirmation unless the user lists several explicitly. Report which succeeded and which failed.

## Examples

- "Investigate active cost anomalies from the last 30 days and rank them by impact."
- "Why did my EC2 costs spike last week? Identify the likely cause and what to check next."
- "Drill into the top three anomalies and tell me which are still ongoing."
- "This anomaly was a planned load test. Mark it as an expected anomaly." Confirm the anomaly and verdict before recording feedback.

## Performance Notes

- Start with the top 3 to 5 anomalies by anomalous spend unless the user requests a different count.
- Reuse one window across anomaly, drilldown, breakdown, and time-series calls so the evidence is comparable.
- Page before quoting totals; one page of anomalies is not a complete inventory.

## Troubleshooting

- **No anomalies returned:** do not claim a clean queue unless an explicit zero or the summary call corroborates it.
- **Missing perspective for step 4:** report that broader cost context is unavailable; the anomaly drilldown can still answer the investigation.
- **Empty drilldown:** report which detail or time-series view returned no data instead of filling in a cause.
- **401 or 403:** report the authentication or CCM permission gap and stop; do not switch transport.
