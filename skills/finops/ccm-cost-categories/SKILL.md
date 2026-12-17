---
name: ccm-cost-categories
description: >-
  Create and edit CCM cost categories (business mappings), including buckets, shared costs, unallocated-cost handling, and tag normalization. Use when the user asks to organize costs by team or environment, add buckets, fix tag drift, or reduce unallocated cost. Do NOT use for cost views; see ccm-views.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: Create and edit cost categories and fix tag drift that causes unallocated cost
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2) and a Harness account with CCM enabled
---

# CCM Cost Categories

Create or edit cost categories (business mappings) step by step, with the user deciding at each key point. A cost category groups costs into named **buckets** (cost targets) by rules, optionally with **shared costs** spread across buckets and a rule for **unallocated** cost.

CCM is account-scoped, so no org or project is needed. Before writes, confirm the account following [scope-establishment.md](../../../references/scope-establishment.md). Tool names below are the Harness MCP server's; your client may add a server prefix. To build views and reports over these buckets use `ccm-views`; to apply savings per team see `ccm-recommendations`.

## Instructions

### Rules

- Answer naturally. Do not mention step numbers. Ask one question at a time and wait for the answer before moving on.
- Keep track of all data (fields, values, costs) throughout the workflow.
- **Confirm before every write.** Do not rely on an automatic review card. Before `harness_create` or `harness_update`, show a plain-language summary and wait for an explicit yes to that exact plan. A decline is final; ask what to change.
- **Edit constraint:** never delete or rename existing buckets, and never remove existing values from buckets. Only append values to existing buckets or add new buckets. (Tag normalization may remove a value from a duplicate bucket only with the user's explicit approval of that specific removal, see [tag-normalization.md](references/tag-normalization.md).)
- Rule construction (the `ViewIdCondition` schema, identifiers, operators, templates) is in [rule-builder.md](../../../references/ccm/rule-builder.md). Do not guess field mappings; that file is the source of truth.
- Retry failed reads up to 3 times. Never automatically retry a create or update: read the current state first to see whether it applied, then ask the user.
- If the user cancels, offer to start over. A 401 means sign-in is missing or expired; a 403 means the credential lacks CCM permission. Report it and stop; do not change transport.

### Operation routing

- **Create:** "create a cost category", "I want to organize costs by...", "new cost category"
- **Edit:** "edit", "update", "modify", "add buckets to", "change my cost category"
- **Normalize tags, drift, unallocated:** "normalize tags", "reduce unallocated cost", "fix cost category drift", "clean up my cost category". Follow [tag-normalization.md](references/tag-normalization.md).

If the user gave a Harness UI URL containing `/cost-categories/<uuid>`, treat it as an edit of that category and use the UUID directly, skipping the selection step. If the intent is unclear, ask whether they want to create, edit, or normalize tags.

### Create

#### 1. Bucketing criteria

Ask what they want to organize costs by (environments, teams, products, ...). Free-text answer.

#### 2. Filter field type

2a. Suggest the most relevant filter types for their criteria (do not list all eight if two or three fit) and confirm one: labels (tags such as team, env, app), an existing cost category, cloud provider, region, AWS fields (account, service, usage type, instance type), GCP fields (project, product, SKU, billing account), Azure fields (subscription, resource group, service, meter), or Kubernetes fields (cluster, namespace, workload).

2b. Fetch the available values for that type. Keep the `identifier`, `fieldId`, `fieldName`, `identifierName`, and the fetched values; you need them to build the rules.

**Labels (two-step).** Fetch keys, pick those matching the user's criteria (case-insensitive; include variants such as `team`, `Team`, `squad`, `owner`), confirm the selection, then fetch values for each key:

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "label_v2_key", "time_filter": "LAST_30_DAYS"}})
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "label_v2", "value_sub_type": "<key_name>", "time_filter": "LAST_30_DAYS"}})
```

**Existing cost category (two-step).** List categories, ask which, then fetch its bucket names by UUID:

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "business_mapping"}})
harness_list({"resource_type": "cost_category"})
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "business_mapping", "value_sub_type": "<cost_category_uuid>"}})
```

**Standard fields (single step).** `value_type` equals the `fieldId`:

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "<fieldId>", "time_filter": "LAST_30_DAYS"}})
```

If no values come back, tell the user and offer a different filter type.

#### 3. Find the All Costs perspective

```
harness_list({"resource_type": "cost_perspective", "search_term": "All Costs", "compact": false})
```

Take the `id` (compact mode strips it, so `compact: false` is required). If it is not found, ask whether to use a different perspective.

#### 4. Fetch cost per value

For each label key or field from step 2b, reuse the same perspective id:

```
harness_list({"resource_type": "cost_breakdown", "compact": false, "params": {"perspective_id": "<from step 3>"}, "filters": {"group_by": "<label key or fieldId>", "time_filter": "LAST_30_DAYS"}})
```

For labels, `group_by` is the label key name. For other types `group_by` works only for these predefined values: `region`, `product`, `cloudProvider`, `awsServicecode`, `awsUsageaccountid`, `awspayeraccountid`, `awsInstancetype`, `awsUsageType`, `awsBillingEntity`, `awsLineItemType`. Any other string is treated as a label key and returns a single `No <field>` bucket, so for GCP project, Azure, or Kubernetes fields cost per value is not available here: show the values without cost and say so. The breakdown pages (default limit 25): compare the response `total` with the number of items and page with `limit` and `offset` until you have every row. Store each field's `[value, cost]` pairs and its total.

#### 5. Select fields and values

Show the fields and values with their costs (for example "team ($12,400, 9 values)") and ask which to use for the categories. Allow several.

#### 6. Group values into buckets

Using only data from steps 2 to 4, group the selected values into named buckets. List every contributing field/key:value pair and its cost, and total each bucket. Do not assume values that were not returned.

#### 7. Confirm the groupings

Present the groupings as a markdown summary and ask whether they look right. If not, revise and re-present until confirmed.

#### 8. Name

Ask for the cost category name.

#### 9. Shared costs

Ask whether to add shared cost buckets: costs such as platform infrastructure or support that get distributed across all buckets. If yes, collect for each: a name and filter rules (build with [rule-builder.md](../../../references/ccm/rule-builder.md)), a strategy of `EQUAL`, `PROPORTIONAL`, or `FIXED`, and for `FIXED` a percentage per cost target that sums to 100. The backend accepts all three; the MCP server's body description lists only `PROPORTIONAL` and `FIXED`, so if `EQUAL` is rejected, offer `PROPORTIONAL` and say why. Build `sharedCosts`:

```json
[
  {"name": "Platform Infra", "rules": [{"viewConditions": ["<ViewIdCondition>"]}], "strategy": "PROPORTIONAL", "splits": null},
  {"name": "Support", "rules": [{"viewConditions": ["<ViewIdCondition>"]}], "strategy": "FIXED", "splits": [{"costTargetName": "Dev", "percentageContribution": 40}, {"costTargetName": "Prod", "percentageContribution": 60}]}
]
```

If no, `sharedCosts` is `[]`.

#### 10. Unallocated costs

Ask how to handle costs that match no bucket: ignore (hide), show as "Unattributed", or show under a custom name.

| Choice | `unallocatedCost` |
|--------|-------------------|
| Ignore | `{"strategy": "HIDE"}` |
| "Unattributed" | `{"strategy": "DISPLAY_NAME", "label": "Unattributed"}` |
| Custom name | `{"strategy": "DISPLAY_NAME", "label": "<user's label>"}` |

The API also supports `{"strategy": "SHARE"}` (distribute across buckets). Offer it if the user asks for unallocated cost to be spread.

#### 11. Confirm and create

Show the whole plan (name, each bucket with its rules in plain language, shared costs, unallocated handling) and wait for an explicit yes. Then create it. Consult [rule-builder.md](../../../references/ccm/rule-builder.md) for the exact `fieldId`, `fieldName`, `identifier`, `identifierName` and `viewOperator` values; do not guess.

```
harness_create({
  "resource_type": "cost_category",
  "body": {
    "name": "<from step 8>",
    "costTargets": [
      {
        "name": "<bucket_name>",
        "rules": [{
          "viewConditions": [{
            "type": "VIEW_ID_CONDITION",
            "viewField": {"fieldId": "<from rule builder>", "fieldName": "<from rule builder>", "identifier": "<from rule builder>", "identifierName": "<from rule builder>"},
            "viewOperator": "IN",
            "values": ["<bucket values from step 4>"]
          }]
        }]
      }
    ],
    "sharedCosts": "<from step 9>",
    "unallocatedCost": "<from step 10>"
  }
})
```

Use values exactly as fetched in steps 2b and 4. For labels, use one `viewCondition` per label key; for all other types, one per bucket. Never use `EQUALS`: when the user says a value equals one or more things, use `IN` with all of them in `values`. Use `LIKE` for pattern matches and `NULL` / `NOT_NULL` (with `values: [""]`) for existence checks. Every label condition uses `identifier: "LABEL_V2"`, `identifierName: "Label V2"`, `fieldId: "labels.value"`, and the key as `fieldName`. Do not send `accountId`; it is injected automatically.

#### 12. Report

Say the cost category was created, and summarize the buckets. If creation fails, show the error and offer to retry or change the plan.

### Edit

**Constraint:** never delete or rename existing buckets, never remove existing values. Only append values to existing buckets or create new buckets.

#### E1. Identify the cost category

From a URL, use the UUID. Otherwise list and ask which:

```
harness_list({"resource_type": "cost_category"})
```

#### E2. Fetch the current configuration

```
harness_get({"resource_type": "cost_category", "resource_id": "<uuid>"})
```

Store as `original_config`, verbatim and never paraphrased or rebuilt from memory: `uuid`, `name`, `costTargets` (every bucket with its rules), `sharedCosts`, `unallocatedCost`. Also keep `original_rules_map`: for each bucket, the exact rules array from the API.

Show a summary: bucket, filter keys, and value count for each, plus the number of shared cost buckets and the unallocated handling. Then ask what they want to change.

#### E3. What to change

One change at a time: add new buckets; add values to existing buckets; rename the cost category; change shared costs; change unallocated handling. Further edits can follow as new requests.

#### E4. Collect changes

- **Add new buckets:** run Create steps 2 to 7 to discover values and group them. New buckets are appended; existing ones are untouched.
- **Add values to existing buckets:** run Create steps 2 to 4 to fetch values, then keep only values not already in any bucket. If none are unassigned, say "All discovered values are already assigned to buckets. No new values to add." and end. Otherwise show the unassigned values with their cost, ask which to add, and for each ask which existing bucket it goes in. Append each value only to the `viewCondition` whose `viewField.fieldId` and `fieldName` match the field type you selected; do not touch conditions for other fields.
- **Rename:** ask for the new name.
- **Shared costs:** run Create step 9. The new selection **replaces** `sharedCosts`.
- **Unallocated:** run Create step 10. The new selection **replaces** `unallocatedCost`.

#### E5. Confirm

Summarize what will change: new buckets, values added per bucket, unchanged buckets, name change, whether shared costs and unallocated handling change. Ask whether to apply. Revise until confirmed.

#### E6. Apply

The update replaces the whole record, and `uuid` must be in the body and match `resource_id`. Build `costTargets` by starting with every bucket from `original_config` verbatim, appending new values to the matching `viewConditions` (never removing any), then appending new buckets. Consult [rule-builder.md](../../../references/ccm/rule-builder.md) for the condition fields.

```
harness_update({
  "resource_type": "cost_category",
  "resource_id": "<uuid>",
  "body": {
    "uuid": "<uuid>",
    "name": "<original or updated name>",
    "costTargets": [<all original buckets preserved + new values appended + new buckets appended>],
    "sharedCosts": "<original or updated from E4>",
    "unallocatedCost": "<original or updated from E4>"
  }
})
```

#### E7. Report

Say the cost category was updated, and list buckets added, values added per bucket, and any other change.

## Examples

- "Create a cost category that splits AWS spend into Production, Staging, and Development using the env label."
- "Add newly discovered team label values to the existing Team cost category without changing its buckets."
- "Normalize tags in my Environment category and show what is currently unallocated before applying changes."
- "Add platform support as a shared cost distributed proportionally across buckets."

## Performance Notes

- Discover label keys once, then fetch values only for keys relevant to the bucketing criteria.
- Reuse the All Costs perspective for every breakdown; parallelize only across different label keys on that same perspective.
- Cost-category updates replace the whole record. Start from the fetched configuration and preserve every bucket and unrelated rule verbatim.
- Use `harness_describe` for current body requirements and follow [schema-validation-loop.md](../../../references/schema-validation-loop.md) on validation errors.

## Troubleshooting

- **No label values:** check resource tagging or choose another filter type; do not invent values.
- **No unassigned values during an edit:** report that all discovered values already belong to buckets and stop without an update.
- **Missing All Costs perspective:** ask which perspective to use rather than guessing an ID.
- **Validation error:** compare the body with `harness_describe` and the rule builder, correct it, and ask before retrying a write.
- **401 or 403:** report the authentication or CCM permission gap and stop; do not switch transport.
