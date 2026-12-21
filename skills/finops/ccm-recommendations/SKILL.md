---
name: ccm-recommendations
description: >-
  Review cloud cost optimization recommendations by savings, team, or cost category, plan rightsizing actions, and manage recommendation state or tickets. Use when the user asks for savings opportunities, rightsizing, idle resources, or team-specific recommendations. Do NOT use for cost anomalies; see ccm-anomaly-investigation, or for general spend analysis; see analyze-costs.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: Cost recommendations by team, rightsizing review, state changes, and tickets
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2) and a Harness account with CCM enabled
---

# CCM Recommendations

Fetch and present cost optimization recommendations, optionally filtered to a team or business unit through cost categories, with savings estimates. CCM is account-scoped, so no org or project is needed. Tool names below are the Harness MCP server's; your client may add a server prefix.

## Instructions

### When to use

- "Get me recommendations", "what can we optimize?", "savings opportunities", "potential savings"
- "Recommendations for [team name]", "recommendations for CCM team", "autostopping recommendations"
- "What resources should we right-size?", "unused resources", "idle resources"
- "Review rightsizing recommendations", "prioritize what to fix first", "create tickets for the top savings" (see Rightsizing review below)

When the user says "[team name] recommendations" (for example "autostopping recommendations"), the team name is a **cost category bucket** to filter by, not a search term. Do not pass `search_term` and do not list `cost_category` resources to find it; follow the workflow below.

Do not use this skill for:
- Cost totals or spend trends: use `analyze-costs`
- Creating or editing perspectives: use `ccm-views`
- Managing cost categories: use `ccm-cost-categories`

### Rules

- Answer naturally. Do not mention step numbers.
- Retry failed reads up to 3 times. Never automatically retry a state change; check the current state first.
- When the user mentions a team, business unit, or grouping, always filter through cost category and bucket (steps 2 and 3) rather than returning everything.
- Never use `harness_list` on `cost_category` to find teams. Use `cost_recommendation_filter`, which returns the lightweight list.
- Never pass `search_term` to `cost_recommendation`; it does not support text search.
- State changes (applied, ignored, savings override) need an explicit yes from the user first.
- A 401 or 403 means authentication or permission is missing. Report it and stop; do not switch transport.

### Step 1: Determine scope

| User intent | Action |
|-------------|--------|
| Generic "get recommendations" | Step 4, no filter |
| "Recommendations for [team or group]" | Step 2 |
| "Top savings", "biggest optimizations" | Step 4 with `sort_by: "MONTHLY_SAVING"` (already the default) |
| "Applied" or "ignored" recommendations | Step 4 with `recommendation_states` |

### Step 2: Discover cost categories

```
harness_list({"resource_type": "cost_recommendation_filter"})
```

This returns cost category names (for example "Team", "Environment", "Business Unit").

If none exist, say:

> No cost categories are configured for this account. Cost categories let you group resources by team, environment, or business unit. Would you like me to show all recommendations instead, or help set up cost categories?

(Setting them up is `ccm-cost-categories`.)

If categories exist, match the user's wording to one: "CCM team" matches a category such as "CCM Team"; "production" matches something like "Environment". If it is ambiguous, ask which category to use.

### Step 3: Get the buckets in the category (required before filtering)

`cost_category` only filters when paired with `cost_buckets`. Passing the category alone is ignored and returns all recommendations. Fetch the buckets first:

```
harness_get({
  "resource_type": "cost_recommendation_filter",
  "params": {"cost_category": "<category_name>"}
})
```

This returns bucket names (for example for "CCM Team": "Autostopping", "BARG", "Commitment Orch", "Gov Cloud").

Match the user's query to a bucket:
- "Autostopping team" and a bucket "Autostopping" exists: use it.
- "CCM team" and the category "CCM Team" has sub-team buckets: ask which sub-team, or if they clearly mean the whole category, pass all its buckets comma-separated.
- No exact match: show the available buckets and ask.

Do not go to step 4b without both `cost_category` and `cost_buckets`.

### Step 4: Fetch recommendations

#### 4a. Total count and stats first

Always fetch the count and stats before details; they use the same filters, so call them together. For `harness_get`, pass filters as top-level `params`, not `filters`. The parameter is `cost_buckets` (plural), not `cost_bucket`.

Without a category filter:

```
harness_get({"resource_type": "cost_recommendation_count"})
harness_get({"resource_type": "cost_recommendation_stats"})
```

With a category filter:

```
harness_get({
  "resource_type": "cost_recommendation_count",
  "params": {"cost_category": "<category_name>", "cost_buckets": "<bucket_name>"}
})
harness_get({
  "resource_type": "cost_recommendation_stats",
  "params": {"cost_category": "<category_name>", "cost_buckets": "<bucket_name>"}
})
```

The stats response includes `totalMonthlySaving` and `totalMonthlyCost`. Use them to report the dollar value of potential savings for the scope.

#### 4b. Top recommendations (limit 10)

Fetch only the top 10 by savings, not everything. For `harness_list`, pass filters inside `filters`. `cost_bucket` (singular) is ignored and the team filter is silently dropped.

Pass `"compact": false` as a **top-level** argument (not inside `params` or `filters`). The default compact mode strips per-item `monthlySaving` and `monthlyCost`, so the rows look savings-less and only the aggregate from 4a survives.

Without a category filter:

```
harness_list({
  "resource_type": "cost_recommendation",
  "compact": false,
  "filters": {"sort_by": "MONTHLY_SAVING", "sort_order": "DESCENDING", "limit": 10}
})
```

With a category filter (several buckets allowed, comma-separated):

```
harness_list({
  "resource_type": "cost_recommendation",
  "compact": false,
  "filters": {
    "cost_category": "<category_name>",
    "cost_buckets": "<bucket1>,<bucket2>",
    "sort_by": "MONTHLY_SAVING",
    "sort_order": "DESCENDING",
    "limit": 10
  }
})
```

The server's defaults match the Open tab of the CCM Recommendations page: `recommendation_states=OPEN`, `min_saving=1`, `days_back=4`. Leave `days_back` at its default. It is a "last processed" freshness window, not the UI date picker (that picker is the applied-at date and only applies to APPLIED recommendations). Do not map the user's "last 30 days" to `days_back`.

#### Optional filters

| Filter | Parameter | Values |
|--------|-----------|--------|
| Minimum savings | `min_saving` | Number, monthly dollars (for example `100`). Default 1 for Open; pass 0 to include sub-$1 recommendations |
| State | `recommendation_states` | `OPEN` (default), `APPLIED`, `IGNORED` (also includes temporarily ignored); comma-separated |
| Resource type | `resource_types` | For example `NODE_POOL`, `WORKLOAD`; comma-separated |
| Applied window | `applied_at_start`, `applied_at_end` | Epoch milliseconds; only with `recommendation_states: "APPLIED"` |
| Sort | `sort_by` | `MONTHLY_SAVING`, `MONTHLY_COST`, `RESOURCE_NAME`; `sort_order` `ASCENDING` or `DESCENDING` |
| Paging | `limit`, `offset` | `limit` default 10 |

Default to `OPEN` unless the user explicitly asks for applied or ignored recommendations. `time_filter` is not honored by `cost_recommendation` list; do not use it.

#### Presentation strategy

- Report the total count from 4a as the overall number of recommendations.
- Show only the top resources from 4b, deduplicated, in the table.
- If total is above 10: "Showing **top 10** resources out of {total} total recommendations." Otherwise: "Showing all {count} recommendations."
- Offer to fetch more or filter further.

### Step 5: Recommendation detail (on follow-up)

```
harness_get({
  "resource_type": "cost_recommendation_detail",
  "params": {"type_path": "<type>", "recommendation_id": "<id>"}
})
```

Valid `type_path` values: `ec2-instance` (AWS EC2), `azure-vm` (Azure VM), `ecs-service` (AWS ECS), `node-pool` (Kubernetes node pool), `workload` (Kubernetes workload).

### Step 6: Present results

#### Deduplicate by resource

The API returns one item per resource and optimization rule combination, so one resource with 8 rules appears as 8 items. Before presenting:

- Count unique `resourceId` values in the current response; that is the resource count to show.
- The API `total` is rule-level items, not unique resources. Never report it as a resource count.
- Show each unique resource once. Do not show a "Rules" column.

#### Summary format

```
**Cost Optimization Recommendations{filter_suffix}**

**Total:** {count_from_4a} recommendations | Potential monthly savings: ${totalMonthlySaving}
**Current monthly cost:** ${totalMonthlyCost}
**Showing:** {top_line}

| # | Resource | Type | Cloud Account | Name |
|---|----------|------|---------------|------|
| 1 | resource-name | EC2/VM/... | account-id | display-name |

{If filtered}: Showing recommendations for **{bucket}** ({category}).

Would you like details on any recommendation, or should I filter further?
```

`{filter_suffix}` is empty when unfiltered, or ` - {bucket} ({category})` when filtered. `{top_line}` is "Top 10 resources (by highest savings)" if the total is above 10, or "All {N} recommendations" otherwise.

Formatting:
- Savings with commas and two decimals (`$1,234.56`).
- Show the last segment of `resourceId` for readability; truncate long ids to the meaningful part.
- Include the state (OPEN, APPLIED, IGNORED) when showing non-OPEN results.

### Step 7: Actions (on user request)

Ask for confirmation before any of these, naming the recommendation and the change.

Mark as applied or ignored:

```
harness_execute({
  "resource_type": "cost_recommendation",
  "action": "update_state",
  "params": {"recommendation_id": "<id>", "state": "APPLIED"}
})
```

Use `"state": "IGNORED"` for ignored (`OPEN` reopens).

Override the savings estimate:

```
harness_execute({
  "resource_type": "cost_recommendation",
  "action": "override_savings",
  "params": {"recommendation_id": "<id>", "overridden_savings": <number>}
})
```

Ticketing actions exist too (`create_jira_ticket`, `create_snow_ticket`, with the connector and ticket details in `body`). Use them only if the user asks, and confirm the connector, project or ticket type, and summary first.

Changing recommendation state needs CCM recommendation manage permission; a 403 means the credential lacks it.

### Rightsizing review

Use when the user wants a prioritized action plan rather than a list. If they give a minimum, such as "only above $100 a month", pass it as `min_saving`.

1. **Stats:** `cost_recommendation_stats` as in 4a (Open-tab defaults; do not widen `days_back` to match a calendar).
2. **By type:** the same call with `params: {"group_by": "type"}` for the split by recommendation type (resize, terminate, and so on). Add `cost_category` and `cost_buckets` for a team.
3. **Items:** `cost_recommendation` list as in 4b with `compact: false`. Raise `limit` if the user wants more than 10; page with `offset`.
4. **Rank** by monthly savings, with annualized (x 12) alongside, in a table: resource, current type or size, recommended type or size, monthly savings, risk. Read current and recommended sizes from the list or from `cost_recommendation_detail`; if they are not in the response, leave the column out rather than guessing. Do not compute a section subtotal by summing one page of rows; use the `totalMonthlySaving` from the stats call.
5. **Risk level**, stated as your judgement and labelled as such: low for idle or unused resources, medium for resizing, high for changes that need load testing first.
6. **Action plan:** group by risk, suggest low-risk first, and note which need testing before they are applied.
7. **Act only on request:** present the plan for review first. Then, for approved items, mark state, or raise tickets with `create_jira_ticket` or `create_snow_ticket` (step 7). Confirm before each.

For a general "optimize my costs" request, do steps 1 to 4 for recommendations, then check anomalies with `ccm-anomaly-investigation`, and prioritize everything by potential savings, each with what, savings, action and risk.

### Follow-ups

- "Show me more": increase `offset` and fetch the next page.
- "Details on #3": `cost_recommendation_detail` with that resource's type and id.
- "Only savings above $500": re-fetch with `min_saving: 500`.
- "What about applied ones?": re-fetch with `recommendation_states: "APPLIED"` (count and stats too).
- "Filter by environment instead": restart from step 2 with the new category.
- "Mark #1 as applied": use `update_state` after confirming.

## Examples

- "Show the top 10 open recommendations by monthly savings."
- "What can the Autostopping team save? Use its cost-category bucket."
- "Build a rightsizing action plan for recommendations above $500 per month, low-risk first."
- "Show applied recommendations for last month and their realized savings."
- "Create a Jira ticket for recommendation three." Confirm the connector, project, issue type, and summary first.

## Performance Notes

- Fetch count and stats together before requesting the item page; use stats for account-wide savings rather than summing one page.
- Pass top-level `compact: false` on recommendation lists so per-item savings and cost remain present.
- Deduplicate by `resourceId` before presentation; the API returns one row per resource and rule combination.


## Troubleshooting

| Scenario | Response |
|----------|----------|
| No recommendations found | "No open recommendations found{ for filter}. All optimizations may already be applied, or the account may not have enough usage data yet." |
| Cost category not found | List the available categories and ask |
| Bucket not found in category | List the available buckets and ask |
| Read fails after 3 retries | "I hit an error fetching recommendations. Please try again." |
| Team requested but no categories exist | Explain cost categories and offer all recommendations instead |
