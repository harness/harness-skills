---
name: ccm-views
description: >-
  Create, update, delete, and clone CCM views (also called perspectives), including filter rules, visualization, folders, and unit cost metrics. Use when the user asks to create or change a cost view or perspective, or mentions views or perspectives. Do NOT use for business classifications; see ccm-cost-categories, or for reading spend; see analyze-costs.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: Create, update, delete, and clone CCM cost views (perspectives)
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2) and a Harness account with CCM enabled
---

# CCM Views (Perspectives)

Create, update, delete, and clone CCM views, with the user deciding at each key point. A view is a saved cost report definition that filters and groups existing cost data.

CCM is account-scoped, so no org or project is needed. Before writes, confirm the account following [scope-establishment.md](../../../references/scope-establishment.md). Tool names below are the Harness MCP server's; your client may add a server prefix.

## Instructions

### Views versus cost categories

- **Views** filter and group existing cost data for reporting.
- **Cost categories** are classifications: they define business groupings applied to cost data before viewing. To categorize costs into teams, products, or environments, use `ccm-cost-categories`.
- To read cost numbers from a view (totals, breakdowns, trends), use `analyze-costs`.

### Rules

- Answer naturally. Do not mention step numbers. Ask one question at a time and wait for the answer before moving on.
- **Confirm before every write.** Do not rely on an automatic review card. Before `harness_create`, `harness_update`, `harness_delete`, or the clone action, show the user a plain-language plan (name, folder, rules, visualization, time range, unit cost) and wait for an explicit yes to that exact plan. A decline is final; ask what to change. Do not carry an earlier approval over to a changed plan.
- **Never modify DEFAULT or SAMPLE views.** Before any update, call `harness_get` and check `viewType`, even if you already have the data from earlier. If it is `DEFAULT` or `SAMPLE`, do not call `harness_update`; offer to create a new CUSTOMER view based on it.
- Rule construction (schema, identifiers, fields, operators, templates) is in [rule-builder.md](../../../references/ccm/rule-builder.md). All filter types use `ViewIdCondition`. Unit cost (`unitMetricInfo`) is in [unit-cost.md](../../../references/ccm/unit-cost.md).
- Request bodies use camelCase (`viewRules`, `viewConditions`, `viewField`, `viewOperator`). MCP tool parameters use snake_case.
- Do not include in bodies: `className`, `accountId`, `createdAt`, `lastUpdatedAt`, `createdBy`, `lastUpdatedBy`.
- Always include `viewType` in update bodies, copied from `harness_get` (`CUSTOMER`).
- Always include in create bodies: `"viewState": "COMPLETED"`, `"viewType": "CUSTOMER"`, `"viewVersion": "v1"`. Omitting `viewState` creates a DRAFT that is hidden from completed lists.
- Retry failed reads up to 3 times. Never automatically retry a create, update, delete, or clone: read the current state first to see whether it applied, then ask the user.
- If the user cancels, acknowledge and offer to start over.
- If it is unclear whether the user wants to create, modify, delete, or clone, ask.

### Operation routing

"View", "views", "perspective", and "perspectives" are synonyms for this skill. The MCP resource type remains `cost_perspective`.

- **Create:** "create a view", "create a perspective", "I want a view for...", "new view", "new perspective", "show me costs by..."
- **Update:** "change the view", "change the perspective", "update my view", "update my perspective", "update filters on...", "rename..." If the target is DEFAULT or SAMPLE, the update flow redirects to create.
- **Delete:** "delete the view", "delete the perspective", "remove..."
- **Clone:** "clone", "duplicate", "copy the view...", "copy the perspective..."

### Create

#### 1. Identify the filter type

If the request names a field, skip the question: "AWS costs in us-east-1" is AWS and region; "by team label" is a label; "by namespace" is Kubernetes; "costs for my cost category X" is a cost category.

Otherwise ask which they want to filter by: labels (tags such as team, env, app), a cost category, cloud provider, region, AWS fields, GCP fields, Azure fields, or Kubernetes fields. Map the answer:

| Selection | identifier | fieldId | identifierName |
|-----------|-----------|---------|----------------|
| Labels | `LABEL_V2` | `labels.value` (fieldName is the label key) | Label V2 |
| Cost Category | `BUSINESS_MAPPING` | the cost category UUID (fieldName is its name) | Cost Categories |
| Cloud Provider | `COMMON` | `cloudProvider` | Common |
| Region | `COMMON` | `region` | Common |
| AWS | `AWS` | user picks a field | AWS |
| GCP | `GCP` | user picks a field | GCP |
| Azure | `AZURE` | user picks a field | Azure |
| Kubernetes | `CLUSTER` | user picks a field | Cluster |

If they chose AWS, GCP, Azure, or Kubernetes without a field, ask which one, offering the fields from [rule-builder.md](../../../references/ccm/rule-builder.md) (for AWS: account, service, instance type, usage type, payer account, billing entity, line item type).

#### 2. Discover available values

Use `cost_filter_value`. All parameters go in `filters`.

**Labels (two-step).** If the user named a key (for example "team"), use it. Otherwise list keys and ask in plain text which to use, suggesting a few you found:

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "label_v2_key", "time_filter": "LAST_30_DAYS", "limit": 1000}})
```

Then the values for the chosen key:

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "label_v2", "value_sub_type": "<key_name>", "time_filter": "LAST_30_DAYS"}})
```

**Cost categories (two-step).** Get names, then bucket names by UUID:

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "business_mapping"}})
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "business_mapping", "value_sub_type": "<cost_category_uuid>"}})
```

Get the UUID from `harness_list({"resource_type": "cost_category"})`.

**Standard fields (single step).** `value_type` is the `fieldId`:

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "<fieldId>", "time_filter": "LAST_30_DAYS"}})
```

Works for `region`, `cloudProvider`, `awsUsageaccountid`, `awsServicecode`, `gcpProjectId`, `azureSubscriptionGuid`, `namespace`, `clusterName`, `workloadName`, and so on.

If nothing is returned, tell the user and suggest checking resource tagging or choosing a different filter type.

#### 3. Validate the values

Include all discovered values by default and show them for validation rather than asking the user to pick:

> I found **N** values for the `<key>` label. All of them will be included in the filter: `value1`, `value2`, ... Would you like to exclude any, or does this look good?

If there are 50 or more, summarize: "Found 120 values for `team`. I'll include all of them. Tell me if you want to narrow this down." Apply any exclusions and keep the final list as the `values` array.

#### 4. More filters?

Ask whether they want another filter condition, noting that separate filters create an OR relationship (each becomes its own rule object; rules are OR-ed, conditions inside one rule are AND-ed). If yes, loop to step 1.

#### 5. Name

Ask for a name (1 to 80 characters), suggesting two or three based on the filters: label `team` with `engineering` and `platform` gives "Engineering & Platform Costs"; region `us-east-1` gives "US East 1 Cost View".

#### 6. Folder

Fetch folders with `compact: false` (compact mode drops the `uuid` field you need):

```
harness_list({"resource_type": "cost_perspective_folder", "compact": false})
```

Exclude system folders named "By Harness" (SAMPLE), "No Folder", or "Root" (case-insensitive); do not offer a root-level option. Sort the rest by `lastUpdatedAt` descending. Offer "Default" first, then the three most recently updated other folders; the user can type any other folder name. Use the selected folder's `uuid` from the response as `folderId`; match typed names case-insensitively against the full list. Never invent a UUID.

#### 7. Visualization and time range

Offer: use defaults (stacked bar chart, daily, last 30 days), stacked line chart, monthly granularity, last 7 days, current month, last month.

| Choice | Field | Value |
|--------|-------|-------|
| Defaults | n/a | `granularity: "DAY"`, `chartType: "STACKED_TIME_SERIES"`, `viewTimeRangeType: "LAST_30"` |
| Stacked line chart | `viewVisualization.chartType` | `STACKED_LINE_CHART` |
| Monthly granularity | `viewVisualization.granularity` | `MONTH` |
| Last 7 days | `viewTimeRange.viewTimeRangeType` | `LAST_7` |
| Current month | `viewTimeRange.viewTimeRangeType` | `CURRENT_MONTH` |
| Last month | `viewTimeRange.viewTimeRangeType` | `LAST_MONTH` |

Other time range types: `LAST_QUARTER`, `CURRENT_QUARTER`, `LAST_3_MONTH`, `CUSTOM` (with `startTime` and `endTime` in epoch milliseconds).

#### 7b. Unit cost

Always ask whether they want a unit cost metric on this view (for example cost per developer or per request). If yes, run the unit cost sub-flow below and include the resulting `unitMetricInfo` in the create body. Skip only if they say no.

#### 8. Confirm and create

Show the plan (name, folder, each rule in plain language, visualization, time range, unit cost) and wait for an explicit yes. Then call the tool. Do not describe the call or claim success without making it.

```
harness_create({
  "resource_type": "cost_perspective",
  "body": {
    "name": "<from step 5>",
    "folderId": "<from step 6>",
    "viewVersion": "v1",
    "viewType": "CUSTOMER",
    "viewState": "COMPLETED",
    "viewRules": [
      {
        "viewConditions": [
          {
            "type": "VIEW_ID_CONDITION",
            "viewField": {
              "fieldId": "<from steps 1-2>",
              "fieldName": "<from steps 1-2>",
              "identifier": "<from step 1>",
              "identifierName": "<from step 1>"
            },
            "viewOperator": "IN",
            "values": ["<from step 3>"]
          }
        ]
      }
    ],
    "viewVisualization": {
      "granularity": "<from step 7, default DAY>",
      "chartType": "<from step 7, default STACKED_TIME_SERIES>",
      "groupBy": {
        "fieldId": "<primary filter fieldId>",
        "fieldName": "<primary filter fieldName>",
        "identifier": "<primary filter identifier>",
        "identifierName": "<primary filter identifierName>"
      }
    },
    "viewTimeRange": {"viewTimeRangeType": "<from step 7, default LAST_30>"},
    "unitMetricInfo": "<from step 7b if configured, omit if skipped>"
  }
})
```

`viewPreferences` is optional on create; omit it unless the user asked for specific cost-dataset preferences. The server fetches the account defaults and applies them.

Afterwards, report the new view's name and id. If creation fails, show the error and offer to retry or change the plan.

### Update

1. **Identify.** Even if the user named one, list to get the correct id, then `harness_get` in step 2:

```
harness_list({"resource_type": "cost_perspective", "filters": {"view_state": "COMPLETED", "view_type": "CUSTOMER"}})
```

If several match, ask which one.

2. **Fetch and check `viewType`.**

```
harness_get({"resource_type": "cost_perspective", "resource_id": "<selected_id>"})
```

If `viewType` is `DEFAULT` or `SAMPLE`: it is read-only. Do not ask what to change, do not call `harness_update`. Say the view is a default system view that cannot be modified and ask whether to create a new custom view based on it with their changes. If yes, jump to Create, pre-populating the rules, visualization and time range, and suggest the name "Custom - <original name>" or "<original name> (Modified)". If no, stop.

If `viewType` is `CUSTOMER`, summarize name, rules, visualization, time range and folder.

3. **Ask what to change.** Options: filter rules, name, visualization (chart type, granularity), time range, folder, unit cost metric. The user may pick several.

4. **Collect changes.** Filter rules: Create steps 1 to 4 (replace or add to the existing rules). Name: step 5. Visualization: step 7. Time range: ask for the new range. Folder: step 6. Unit cost: sub-flow below.

5. **Confirm, then apply.** Re-check that `viewType` is `CUSTOMER`; if not, redirect to Create. Show a before-and-after of the changes and wait for an explicit yes. The update replaces the whole record, so merge the changes into the object from step 2:

```
harness_update({
  "resource_type": "cost_perspective",
  "resource_id": "<id>",
  "body": {
    "uuid": "<id>",
    "name": "<current or updated name>",
    "viewType": "CUSTOMER",
    "viewVersion": "<from harness_get>",
    "viewPreferences": {<from harness_get>},
    "dataSources": [<from harness_get>],
    "viewRules": [<current or updated rules>],
    "viewVisualization": {<current or updated>},
    "viewTimeRange": {<current or updated>},
    "folderId": "<current or updated>"
  }
})
```

Copy `viewVersion`, `viewPreferences`, `dataSources` and any existing `unitMetricInfo` verbatim from `harness_get` unless the user is changing them. The `uuid` in the body must match `resource_id`.

### Unit cost sub-flow

Use when the user picks unit cost on update, or asks to add or change a unit cost on a view. The full schema and templates are in [unit-cost.md](../../../references/ccm/unit-cost.md).

1. **Understand the formula.** Ask what they want to measure (for example "cost per developer" or "cloud spend as a percentage of revenue"). Extract whether the numerator is the full view cost or a filtered subset, what the denominator metric is, and any scaling (per 1K, per 1M, percentage).
2. **Check existing metrics.**

```
harness_list({"resource_type": "unit_metric"})
```

If the denominator metric exists, note its identifier and `type`: use a METRIC operand for a stored MANUAL metric and a DERIVED operand for a computed metric. DERIVED metrics have no stored records to seed. If a MANUAL metric does not exist, tell the user and ask for daily values to seed it (for example "April 1: 150, April 2: 152"). Creating a metric writes data: show the identifier, name, aggregation and records and get an explicit yes first, then follow the create instructions and the field-name caveat in [unit-cost.md](../../../references/ccm/unit-cost.md). Unit metrics need the `CCM_UNIT_COST_METRICS` feature flag; a 403 means it is off or the user lacks `ccm_unitCost_edit`.

3. **Build `unitMetricInfo`.** Match the request to a template in [unit-cost.md](../../../references/ccm/unit-cost.md): full cost / metric (template 1), filtered numerator (2), compound numerator (3), net cost (4), per 1K or 1M (5), metric / metric (6), percentage (7), or a DERIVED denominator (8). Set `followViewFilters` to `false` to use the saved view rules, or `true` only when the user wants the unit cost to follow the current Cost Explorer filters. If the view already has `unitMetricInfo`, append; replace only if the user explicitly asks. Show the formula in words ("Total view cost / Developer Count") and the metric id and wait for a yes.
4. **More?** Ask whether to add another unit cost. Loop until they are done, then include the full array in the create (step 8) or update (step 5).

### Delete

1. Identify the view as in Update step 1.
2. Ask for explicit confirmation: "Delete the view '<name>'? This cannot be undone." If no, end.
3. Delete and report:

```
harness_delete({"resource_type": "cost_perspective", "resource_id": "<id>"})
```

### Clone

1. Identify the source view as in Update step 1.
2. Ask for the clone name, and optionally a folder (Create step 6).
3. Confirm the clone (source, new name, destination folder), then execute:

```
harness_execute({
  "resource_type": "cost_perspective",
  "action": "clone",
  "resource_id": "<source_id>",
  "params": {"clone_name": "<from step 2>", "destination_folder_id": "<folder uuid, optional>"}
})
```

Report the new view's name and id.


## Examples

- "Create a view for AWS EC2 spend in us-east-1, grouped by service."
- "Update my perspective to show only production accounts." Perspective wording follows the same update flow.
- "Clone the Production view into the Default folder and name it Production - EU."
- "Add a cost-per-developer unit metric to my Engineering view."
- "Rename my custom view and switch it to monthly granularity." Re-fetch it and verify `viewType` before updating.

## Performance Notes

- Discover filter values once and reuse them when constructing rules and choosing the visualization group-by.
- Fetch folders with `compact: false`; compact responses omit the UUID needed for `folderId`.
- View updates replace the whole record. Preserve fields from `harness_get` unless the user is changing them.
- Use `harness_describe` for current body requirements and follow [schema-validation-loop.md](../../../references/schema-validation-loop.md) on validation errors.


## Troubleshooting

- Timeout or network failure on a read: retry up to 3 times, then ask the user. On a write, check current state before any retry.
- User cancels: "No problem. Would you like to start over or try something else?"
- No values found in discovery: tell the user; suggest checking resource tagging or another filter type.
- No views found for update, delete, or clone: say so and suggest creating one.
- 401: authentication is missing or expired; redo the sign-in. 403: the credential lacks permission for CCM views; report it and stop rather than changing transport or scope.
