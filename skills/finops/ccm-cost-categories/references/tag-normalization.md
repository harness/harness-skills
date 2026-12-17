# CCM Cost Category Tag Normalization

Review an existing cost category against live cloud labels, detect drift (new or
missing tag values), and normalize buckets to reduce unallocated cost. Part of
[ccm-cost-categories](../SKILL.md); follow the steps in order. Tool names are the
Harness MCP server's; your client may add a server prefix.

---

## Workflow Guidelines

- Interact naturally. Do not mention step numbers or phases.
- Follow steps in order and wait for the user where the step says so.
- Keep track of all data (fields, values, costs, rules) throughout the workflow.
- **Rule construction:** [rule-builder.md](../../../../references/ccm/rule-builder.md) is the authoritative reference for the ViewIdCondition schema, identifiers, operators, and JSON templates.
- Retry failed reads up to 3 times before asking the user. Never automatically retry the update: read the category first to see whether it applied. If the user cancels, offer to start over.
- **Constraint:** never delete or rename existing buckets. Only append values to existing buckets, or add a new bucket when a value truly fits none.

---

## Step 1: Ask which cost category to review

Ask in plain text: "Which cost category would you like me to review for tag drift? I'll check it against your live cloud labels and identify any values that are falling into Unallocated." Wait for the answer and keep the name or id. If they already named one, skip the question.

---

## Step 2: Fetch Existing Cost Category and Store as `original_rules_map`

### 2a: List cost categories and find the target

```
harness_list({"resource_type": "cost_category"})
```

Find the cost category matching the user's input (case-insensitive match on name). Extract its UUID.

### 2b: Fetch the full cost category definition

```
harness_get({"resource_type": "cost_category", "resource_id": "<uuid>"})
```

From the response, extract and store the following. These extractions are the ground truth for the entire workflow — they must never be paraphrased, summarized, or reconstructed from memory.

**A. Infer the bucketing criteria** from the `costTargets[].name` values.

Example:
```
costTargets: [CDP Team, CDS Team, CCM Team, DevOps Team, Individual Contributors]
-> Criteria: "team"
```

**B. Store `original_rules_map`** — a verbatim copy of every bucket's full rules structure, exactly as returned by the API. This variable is the immutable source of truth used in Steps 6 and 8.

Extract from `costTargets[].rules[0].viewConditions[]` — each label viewCondition has `viewField.fieldName` (the label key) and `values` (the list of values for that key). Only label conditions (`identifier` `LABEL_V2` or the deprecated `LABEL`) go in the map. Keep any non-label condition, and any rule after `rules[0]`, aside and preserve it verbatim in Step 8. If a bucket's existing label conditions use `LABEL`, keep that identifier when rebuilding them rather than switching.

Structure of `original_rules_map`:
```
{
  "<bucket_name>": {
    "<fieldName>": ["<value1>", "<value2>", ...]   <- exact strings, case-preserved
  }
}
```

Concrete example (from API response where `viewField.fieldId` = `"labels.value"`, `viewField.fieldName` = key name):
```
original_rules_map = {
  "Production": {
    "environment": ["prod", "production"],
    "Environment": ["production", "Production", "Production1"]
  },
  "Staging": {
    "environment": ["stage", "staging"]
  },
  "Development": {
    "environment": ["dev", "development"],
    "Environment": ["dev"]
  }
}
```

**CRITICAL:** Every key name and every value string must be stored exactly as it appears in the API response — including exact casing, spacing, and special characters. Do not normalize, deduplicate, or infer anything.

**C. Also extract `sharedCosts`** buckets into `original_rules_map` using the same structure.

**D. Store `keys_in_rules`** — the full list of unique label keys across all buckets:
```
keys_in_rules = ["team", "Team", "Owner"]
```

**Error handling:** If the cost category is not found, tell the user and ask for a different one.

---

## Step 3: Fetch All Live Label Keys

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "label_v2_key", "time_filter": "LAST_30_DAYS"}})
```

From the response, identify all keys that are **semantically related** to the bucketing criteria identified in Step 2.

**Key matching logic:**
- For "team" criteria: match `team`, `Team`, `TEAM`, `squad`, `group`, `owner`, `Owner`
- For "environment" criteria: match `env`, `Env`, `ENV`, `environment`, `stage`, `tier`
- For "product" criteria: match `product`, `app`, `application`, `service`
- Use case-insensitive matching and consider common variations.

Also include all keys already present in `keys_in_rules` (from Step 2D) — even if they don't appear semantically obvious.

Store the matched keys as `cloud_keys`.

---

## Step 4: Fetch Live Label Values + Costs

### 4a: Get All Costs perspective ID

```
harness_list({"resource_type": "cost_perspective", "search_term": "All Costs", "compact": false})
```

Extract the `id` field. (`compact: false` required — compact mode strips the `id`.)

### 4b: Fetch values and costs for each key

**Performance:** Issue the `cost_breakdown` calls (one per key) together rather than one after another. Every call must reuse the same `perspective_id` from 4a. Do not fan out across user or folder perspectives.

For each key in `cloud_keys`:

```
harness_list({"resource_type": "cost_breakdown", "compact": false, "params": {"perspective_id": "<from 4a>"}, "filters": {"group_by": "<key_name>", "time_filter": "LAST_30_DAYS", "limit": 100}})
```

`cost_breakdown` defaults to 25 rows and truncates silently: compare the response `total` with the number of items and page with `filters.limit` and `filters.offset` until you have every row. Spend with no value for the key appears as an item named `No <key>`; it is untagged cost, not a value to add to a bucket.

Store results as `cloud_values_map` — a lookup of all live values and their costs per key:
```
cloud_values_map = {
  "team":  { "CDP": $X, "CDS": $Y, "devops": $Z, "ccm-new": $W, ... },
  "Team":  { "CDP Team": $X, "CDS": $Y, ... },
  "Owner": { "CDP": $X, "cdp-team": $Y, ... }
}
```

**Error handling:** If no cost data is returned, inform the user: "No cost data was found for the labels in this cost category. There may be no spending in the last 30 days." Ask if they want to proceed.

---

## Step 5: Run Gap Detection

Using `original_rules_map` (Step 2) and `cloud_values_map` (Step 4), detect the following:

### Scenario A + C — Missing Values (Unallocated Costs)

For each key in `cloud_keys`, find values present in `cloud_values_map` that do not appear in ANY bucket's value list in `original_rules_map` for that key.

```
cloud_values_map["team"] = [CDP, CDS, CCM, DevOps, platform, devops, ccm-new, ccm-qa]
original_rules_map covers for key "team":
  CDP Team         -> [CDP, CDP QA Team, cdp-qa, CDP Team]
  CDS Team         -> [CDS]
  CCM Team         -> [CCM]
  DevOps Team      -> [DevOps, platform]
  Individual Contribs -> [abhishek, anshul, ...]

Not covered:  [devops, ccm-new, ccm-qa]  <- going Unallocated
```

For each missing value, use semantic similarity against bucket names in `original_rules_map` to suggest the correct bucket:
- `devops` -> **DevOps Team** (case variant of `DevOps`)
- `ccm-new`, `ccm-qa` -> **CCM Team** (variant of `CCM`)

Store as `gaps`:
```
gaps = [
  { key: "team", missing_value: "devops",  cost: $Z, suggested_bucket: "DevOps Team" },
  { key: "team", missing_value: "ccm-new", cost: $W, suggested_bucket: "CCM Team" },
  { key: "team", missing_value: "ccm-qa",  cost: $V, suggested_bucket: "CCM Team" }
]
```

Note: This single check covers both "rules never captured it" (Scenario A) and "new value appeared recently" (Scenario C). The fix is identical — append to the right bucket.

### Scenario B — Conflicting Values Across Buckets

Look for values that appear in more than one bucket in `original_rules_map` for the same key, or where case/format variants of the same value are split across different buckets.

Store as `conflicts`:
```
conflicts = [
  { key: "team", value: "DevOps", bucket_a: "DevOps Team", bucket_b: "Platform Team", conflict_type: "duplicate" }
]
```

### Values that cannot be matched

If any missing values cannot be confidently matched to an existing bucket, store them separately:
```
unmatched = [
  { key: "team", missing_value: "new-team-xyz", cost: $N }
]
```

These will be presented to the user for manual assignment in Step 7.

---

## Step 6: Build `updated_rules_map` by Appending Gaps to `original_rules_map`

**CRITICAL:** This step works by taking `original_rules_map` as the immutable base and appending only. It never reconstructs, summarizes, or replaces any part of `original_rules_map`.

**Algorithm:**

1. Start: set `updated_rules_map` = deep copy of `original_rules_map`. Every bucket, every key, every value string must be present — identical to Step 2.

2. For each entry in `gaps` (from Step 5):
   - Identify the `suggested_bucket` for the missing value.
   - For EVERY key that exists for that bucket in `original_rules_map`, append the `missing_value` to that key's value list.
   - IMPORTANT: append to all keys uniformly — if the bucket has keys `team`, `Team`, and `Owner`, the new value must be added to all three, not just the one where the gap was detected.

3. For each entry in `conflicts` (from Step 5), propose keeping the value in the canonical bucket only. This is the one case where a value is removed from an existing bucket, which conflicts with the append-only rule, so **do not apply it unless the user explicitly approves that specific removal in Step 7**. If they decline, leave both buckets as they were. When approved, remove the value only from the duplicate bucket and change nothing else in it.

4. Recalculate total cost for each affected bucket by summing costs from `cloud_values_map` for all values now in that bucket.

Example — before and after for DevOps Team:
```
original_rules_map["DevOps Team"] = {
  "team":  ["DevOps", "platform"],
  "Team":  ["DevOps", "platform"],
  "Owner": ["DevOps", "platform"]
}

gaps entry: { key: "team", missing_value: "devops", suggested_bucket: "DevOps Team" }

updated_rules_map["DevOps Team"] = {
  "team":  ["DevOps", "platform", "devops"],   <- appended
  "Team":  ["DevOps", "platform", "devops"],   <- appended to ALL keys
  "Owner": ["DevOps", "platform", "devops"]    <- appended to ALL keys
}
```

**Verification check before proceeding:**

Before storing `updated_rules_map`, verify the following:
1. Count the buckets in `updated_rules_map` and compare against `original_rules_map`.
2. The count must be at least the original count (new buckets may be added for `unmatched` values, but no bucket from `original_rules_map` may be missing).
3. For each bucket, count the keys. Every bucket in `updated_rules_map` must have the same number of keys as it did in `original_rules_map`. If any key is missing, add it back verbatim.
4. For each bucket and key, verify the original values are all still present, except a value whose removal the user approved as a conflict resolution. If any other original value is missing, add it back.

If any of checks 1-4 fail, correct `updated_rules_map` before proceeding to Step 7. Never proceed with a reduced or incomplete `updated_rules_map`.

Store the verified `updated_rules_map` for use in Steps 7 and 8.

---

## Step 7: Present the changes and confirm

Present the analysis and proposed changes as a markdown summary. Include:

1. **Drift summary** — how many values are unallocated, total cost impact
2. **Proposed additions per bucket** — show each bucket that would gain new values, with the new values highlighted and their costs
3. **Conflicts** (if any) — values claimed by multiple buckets
4. **Unmatched values** (if any) — values that need manual assignment

**Example presentation:**

"I analyzed your cost category against live cloud labels from the last 30 days. Here's what I found:

**Tag Drift Summary:**
- Unallocated values found: 3
- Estimated cost going to Unallocated: $430.00

**Proposed Changes:**

| Bucket | New Values to Add | Cost Recaptured |
|--------|-------------------|-----------------|
| DevOps Team | `devops` | $200.00 |
| CCM Team | `ccm-new`, `ccm-qa` | $230.00 |

**Unmatched (need your input):**
- `new-team-xyz` ($150.00) — which bucket should this go into?

Does this look correct? Would you like to make any changes before I apply it?"

If there are `unmatched` values, ask which bucket they should go into, or whether a new bucket should be created. If there are `conflicts`, list each proposed removal separately and ask for approval of each.

Wait for the user to confirm or change the plan.

If user requests changes:
- Apply the requested changes to `updated_rules_map`.
- Re-present the updated summary.
- Repeat until the user confirms satisfaction.

---

## Step 8: Apply the update

Make the tool call only after the user confirmed the plan in Step 7, in a response after that confirmation. Do not describe the call instead of making it.

The update replaces the whole record. `uuid` must be in `body` and match `resource_id`; the API rejects the request without it. Do not send `accountId`; it is injected automatically.

```
harness_update({
  "resource_type": "cost_category",
  "resource_id": "<uuid from Step 2a>",
  "body": {
    "uuid": "<uuid from Step 2a>",
    "name": "<original cost category name>",
    "costTargets": [
      {
        "name": "<bucket_name>",
        "rules": [{
          "viewConditions": [
            {
              "type": "VIEW_ID_CONDITION",
              "viewField": {"fieldId": "labels.value", "fieldName": "<label_key>", "identifier": "LABEL_V2", "identifierName": "Label V2"},
              "viewOperator": "IN",
              "values": ["<all values for this key in this bucket>"]
            }
          ]
        }]
      }
    ],
    "sharedCosts": "<preserved from original>",
    "unallocatedCost": "<preserved from original>"
  }
})
```

**Payload field reference:**
- `fieldId`: Always `"labels.value"` for label-based rules
- `fieldName`: The actual label key name (e.g., `"environment"`, `"Environment"`) — case-sensitive
- `identifier` / `identifierName`: `"LABEL_V2"` / `"Label V2"` for new conditions; a condition that already uses the deprecated `"LABEL"` keeps it when only its values change (see [rule-builder.md](../../../../references/ccm/rule-builder.md))
- `viewConditions`: One entry per label key within the same rule (multiple keys = AND logic)
- `uuid`: The cost category UUID (same as `resource_id`)
- `unallocatedCost`: Preserve full object including `strategy`, `label`, `sharingStrategy`, `splits`

**Example — bucket with two label keys:**
```json
{
  "name": "Production",
  "rules": [{
    "viewConditions": [
      {
        "type": "VIEW_ID_CONDITION",
        "viewField": {"fieldId": "labels.value", "fieldName": "environment", "identifier": "LABEL_V2", "identifierName": "Label V2"},
        "viewOperator": "IN",
        "values": ["prod", "production"]
      },
      {
        "type": "VIEW_ID_CONDITION",
        "viewField": {"fieldId": "labels.value", "fieldName": "Environment", "identifier": "LABEL_V2", "identifierName": "Label V2"},
        "viewOperator": "IN",
        "values": ["production", "Production", "Production1"]
      }
    ]
  }]
}
```

**Source of truth for this step:**

Build `costTargets` from the verified `updated_rules_map` (Step 6), which already holds `original_rules_map` plus the appended gap values, any approved conflict removals, and any new buckets.

**Build algorithm, in this order:**
1. Iterate every bucket in `original_config.costTargets`, so all buckets are present.
2. For each bucket, create one label `viewCondition` per label key in `updated_rules_map`, with `fieldId` set to `"labels.value"` and `fieldName` set to the key name.
3. **Preserve verbatim** anything the map does not represent: viewConditions that are not label conditions (other identifiers such as AWS or COMMON fields), and every rule after `rules[0]`. Rules are OR-ed, so dropping one silently removes cost from the bucket. Keep them in their original position within the bucket.
4. Label viewConditions for a bucket's first rule go in that rule's `viewConditions` array.
5. Append any new buckets for `unmatched` values the user assigned to a new bucket.

The result contains every original bucket, with all original keys and values intact except a conflict removal the user approved, plus the appended gap values.

---

## Step 9: Report

Tell the user the cost category was updated and that the added tag values should now be captured instead of falling into Unallocated. Do not promise a dollar amount; the recaptured cost is an estimate from the last 30 days.

Summarize:
- Number of new values added
- Which buckets were updated
- Estimated cost recaptured from Unallocated (from the 30-day figures in Step 4)

---

## Data Flow Summary

```
harness_list (cost_category)
harness_get  (cost_category, uuid)
        |
        v
Store original_rules_map (verbatim, immutable)
Infer bucketing criteria
        |
        v
harness_list (label_v2_key)     -> cloud_keys
harness_list (cost_breakdown)   -> cloud_values_map (values + costs per key)
        |
        v
Gap detection (Step 5):
  gaps      = cloud_values_map values not in any original_rules_map bucket
  conflicts = same value claimed by multiple buckets
  unmatched = values that can't be confidently assigned
        |
        v
Build updated_rules_map (Step 6):
  = deep copy of original_rules_map
  + gaps appended to all keys of suggested bucket
  + conflicts resolved (remove from duplicate bucket only)
        |
        v
Present changes as text summary (Step 7), wait for approval
  Loop until user satisfied
        |
        v
Apply via harness_update (Step 8)
        |
        v
Done
```

---

## Tool Reference

| Step | Tool | Purpose |
|------|------|---------|
| 2a | `harness_list` (cost_category) | List cost categories to find UUID |
| 2b | `harness_get` (cost_category) | Fetch existing bucket rules -> `original_rules_map` |
| 3 | `harness_list` (cost_filter_value, label_v2_key) | Fetch all live label keys |
| 4a | `harness_list` (cost_perspective) | Get All Costs perspective ID |
| 4b | `harness_list` (cost_breakdown) | Fetch live values + costs -> `cloud_values_map` |
| 7 | Text presentation | Show `updated_rules_map` + explain changes |
| 8 | `harness_update` (cost_category) | Apply `updated_rules_map` |

---

## Key Constraints

1. **Never delete existing buckets**: only append values or create new buckets.
2. **Never rename existing buckets** — bucket names are immutable.
3. **Never remove existing values** from buckets, except a conflict removal the user explicitly approved.
4. **Preserve sharedCosts and unallocatedCost** settings from the original.
5. **Case-sensitive matching** — `DevOps` and `devops` are different values; both must be added if both exist in live labels.
6. **All keys get the value** — when adding a value to a bucket, add it to ALL keys in that bucket, not just the key where the gap was detected.
