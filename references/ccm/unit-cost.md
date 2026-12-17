# CCM Unit Cost — Configuration Reference

This reference documents the `unitMetricInfo` structure used on Perspectives to define
cost-per-unit formulas (cost per developer, per request, per flight, etc.). Use this
as the single source of truth when constructing or modifying unit cost configurations.

## Key Concepts

- **Unit Metric**: A custom time-series (daily values) ingested via API — e.g., developer count, request count, flights operated
- **Unit Cost**: The result of dividing perspective cost (numerator) by a unit metric (denominator) — e.g., $5.20/developer/day
- **unitMetricInfo**: The configuration array on a perspective that defines one or more unit cost formulas
- **Operand**: A building block in the formula — VIEW (cost from the view), METRIC (a stored custom time-series), or DERIVED (a metric computed from a BigQuery column)

## Prerequisites

- Feature flag `CCM_UNIT_COST_METRICS` must be enabled on the account
- RBAC permissions: `ccm_unitCost_view`, `ccm_unitCost_edit`

---

## unitMetricInfo Schema

`unitMetricInfo` is an **array** on the perspective body. Each entry defines one unit cost formula:

```json
{
  "unitMetricInfo": [
    {
      "name": "<display name for this unit cost>",
      "kind": "DIVISION",
      "type": "COST",
      "followViewFilters": false,
      "unitMetricNumerator": {
        "operands": [<operand>, ...],
        "operators": []
      },
      "unitMetricDenominator": {
        "operands": [<operand>, ...],
        "operators": []
      }
    }
  ]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `name` | Yes | Display name for this unit cost row (max 80 chars) |
| `kind` | No | `DIVISION` (numerator / denominator) or `FORMULA` (general evaluation); defaults to `DIVISION` |
| `type` | No | `COST` for standard unit cost formulas, `PERCENTAGE` for ratio/percentage formulas; defaults to `COST` |
| `followViewFilters` | No | `true` follows the current Cost Explorer filters; `false` or omitted uses the view's saved rules. Stored METRIC operands have no cost dimensions and always use their full stored value |
| `unitMetricNumerator` | Yes | Expression defining the cost (top of fraction) |
| `unitMetricDenominator` | Yes for `DIVISION` | Expression defining the unit count (bottom of fraction); may be omitted for a standalone metric value |

### Expression Structure

Both numerator and denominator have:
- `operands`: Array of operand objects (1 or more)
- `operators`: Array of binary operators between operands (length = operands.length - 1). For a single operand, send `[]` (the UI shape); `null` is also accepted.

A view can have at most 10 unit cost rows. Each expression can have at most 2 operands.

---

## Operand Types

### VIEW Operand

Represents cost from the enclosing perspective, optionally narrowed by filters.

```json
{
  "type": "VIEW",
  "operandName": "<unique label>",
  "multiplier": 1.0,
  "filters": [<QLCEViewFilterWrapper>, ...]
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `type` | Yes | Must be `"VIEW"` |
| `operandName` | Yes | Unique label within the unit metric row (max 80 chars) |
| `filters` | No | Array of `QLCEViewFilterWrapper` objects — narrows which costs from the perspective to include |
| `multiplier` | No | Scale factor (default 1.0) |

When `filters` is omitted or empty, the VIEW operand has no extra operand-level filters; it still uses the enclosing view's rules. An empty array, as emitted by the UI, is valid.

### METRIC Operand

Represents daily time-series values from a unit metric.

```json
{
  "type": "METRIC",
  "operandName": "<unique label>",
  "metricId": "<unit_metric_identifier>",
  "multiplier": 1.0
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `type` | Yes | Must be `"METRIC"` |
| `operandName` | Yes | Use the metric's display name from `harness_list` with `resource_type: "unit_metric"` (max 80 chars) |
| `metricId` | Yes | Identifier of an existing unit metric (from `harness_list` with `resource_type: "unit_metric"`) |
| `multiplier` | No | Scale factor (default 1.0); use 0.001 for "per 1K", 0.000001 for "per 1M". Set to `null` or omit for default. |

**Note:** METRIC operands can appear in BOTH numerator and denominator. When the numerator is also a METRIC (not VIEW), the formula divides one custom time-series by another — useful for segmented unit costs where cost data is ingested as a metric per team/segment. Use METRIC only for a stored, MANUAL unit metric.

### DERIVED Operand

Represents a DERIVED unit metric computed dynamically from a BigQuery column. These metrics have no stored daily records to seed.

```json
{
  "type": "DERIVED",
  "operandName": "<unique label>",
  "metricId": "<derived_unit_metric_identifier>",
  "multiplier": 1.0
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `type` | Yes | Must be `"DERIVED"` |
| `operandName` | Yes | Unique label within the expression (max 80 chars) |
| `metricId` | Yes | Identifier of an existing DERIVED unit metric, such as `default_genai_openai_requests` |
| `multiplier` | No | Scale factor (default 1.0); omit when no scaling is needed |

DERIVED operands can appear in either expression. They have no operand-level `filters`; their query is scoped to the enclosing view. `followViewFilters: false` uses the view's saved rules, while `true` applies the current Cost Explorer filters when the UI evaluates the metric. Check the metric's `type` from `harness_list` with `resource_type: "unit_metric"` before choosing DERIVED versus METRIC.

---

## Binary Operators

Used between operands in an expression:

| Operator | Meaning |
|----------|---------|
| `ADD` | Sum of operands |
| `SUBTRACT` | Difference (left minus right) |
| `MULTIPLY` | Product |
| `DIVIDE` | Quotient |

---

## VIEW Operand Filters (QLCEViewFilterWrapper)

The `filters` field on a VIEW operand narrows which costs from the perspective to include.
Each wrapper contains exactly ONE of: `idFilter`, `timeFilter`, or `viewMetadataFilter`.
Multiple wrappers in the array are ANDed together.

```json
{
  "idFilter": {
    "field": {
      "fieldId": "<field_id>",
      "fieldName": "<display_name>",
      "identifier": "<data_source>",
      "identifierName": "<data_source_display>"
    },
    "operator": "<IN|NOT_IN|LIKE|NULL|NOT_NULL|EQUALS>",
    "values": ["<value1>", "<value2>"]
  }
}
```

Refer to [rule-builder.md](rule-builder.md) for the full field/identifier/operator reference. Common examples for unit cost:

| Filter for | fieldId | identifier |
|------------|---------|-----------|
| AWS service | `awsServicecode` | AWS |
| AWS account | `awsUsageaccountid` | AWS |
| GCP product | `gcpProduct` | GCP |
| Azure service | `azureServiceName` | AZURE |
| Region | `region` | COMMON |
| Label | `labels.value` | LABEL / LABEL_V2 |

---

## JSON Templates

### 1. Simple division — Total cost / Metric

Most common pattern: full perspective cost divided by a single metric.

```json
{
  "name": "Cost per Developer",
  "kind": "DIVISION",
  "type": "COST",
  "unitMetricNumerator": {
    "operands": [{
      "type": "VIEW",
      "operandName": "totalCost",
      "multiplier": null
    }],
    "operators": []
  },
  "unitMetricDenominator": {
    "operands": [{
      "type": "METRIC",
      "operandName": "Developer Count",
      "metricId": "developer_count",
      "multiplier": null
    }],
    "operators": []
  }
}
```

### 2. Filtered numerator — Subset of perspective cost / Metric

Only EC2 costs from the perspective, divided by instance count.

```json
{
  "name": "EC2 Cost per Instance",
  "kind": "DIVISION",
  "type": "COST",
  "unitMetricNumerator": {
    "operands": [{
      "type": "VIEW",
      "operandName": "ec2Cost",
      "filters": [{
        "idFilter": {
          "field": { "fieldId": "awsServicecode", "fieldName": "Service", "identifier": "AWS", "identifierName": "AWS" },
          "operator": "IN",
          "values": ["AmazonEC2"]
        }
      }],
      "multiplier": null
    }],
    "operators": []
  },
  "unitMetricDenominator": {
    "operands": [{
      "type": "METRIC",
      "operandName": "EC2 Instance Count",
      "metricId": "ec2_instance_count",
      "multiplier": null
    }],
    "operators": []
  }
}
```

### 3. Compound numerator — Sum of multiple cost slices

EC2 + EKS costs combined, divided by CPU hours.

```json
{
  "name": "Compute Cost per CPU Hour",
  "kind": "DIVISION",
  "type": "COST",
  "unitMetricNumerator": {
    "operands": [
      {
        "type": "VIEW",
        "operandName": "ec2Cost",
        "filters": [{ "idFilter": { "field": { "fieldId": "awsServicecode", "fieldName": "Service", "identifier": "AWS", "identifierName": "AWS" }, "operator": "IN", "values": ["AmazonEC2"] } }],
        "multiplier": null
      },
      {
        "type": "VIEW",
        "operandName": "eksCost",
        "filters": [{ "idFilter": { "field": { "fieldId": "awsServicecode", "fieldName": "Service", "identifier": "AWS", "identifierName": "AWS" }, "operator": "IN", "values": ["AmazonEKS"] } }],
        "multiplier": null
      }
    ],
    "operators": ["ADD"]
  },
  "unitMetricDenominator": {
    "operands": [{
      "type": "METRIC",
      "operandName": "Total CPU Hours",
      "metricId": "total_cpu_hours",
      "multiplier": null
    }],
    "operators": []
  }
}
```

### 4. Net cost — Cost minus savings / Metric

Amortized cost minus potential savings, divided by resource count.

```json
{
  "name": "Net Cost per Resource",
  "kind": "DIVISION",
  "type": "COST",
  "unitMetricNumerator": {
    "operands": [
      { "type": "VIEW", "operandName": "amortizedCost", "multiplier": null },
      { "type": "METRIC", "operandName": "Potential Savings", "metricId": "potential_savings", "multiplier": null }
    ],
    "operators": ["SUBTRACT"]
  },
  "unitMetricDenominator": {
    "operands": [{
      "type": "METRIC",
      "operandName": "Resource Count",
      "metricId": "resource_count",
      "multiplier": null
    }],
    "operators": []
  }
}
```

### 5. Scale selector — Cost per 1K requests

Use `multiplier: 0.001` on the denominator to get cost-per-thousand.

```json
{
  "name": "Cost per 1K Requests",
  "kind": "DIVISION",
  "type": "COST",
  "unitMetricNumerator": {
    "operands": [{
      "type": "VIEW",
      "operandName": "apiCost",
      "multiplier": null
    }],
    "operators": []
  },
  "unitMetricDenominator": {
    "operands": [{
      "type": "METRIC",
      "operandName": "API Request Count",
      "metricId": "api_request_count",
      "multiplier": 0.001
    }],
    "operators": []
  }
}
```

### 6. METRIC / METRIC — Segmented unit cost per team

Both numerator and denominator are custom metrics. Useful when cost per segment is ingested externally (e.g., cost and VM count per team). Multiple entries in the `unitMetricInfo` array — one per segment.

```json
[
  {
    "name": "Cost per VM for Marketing",
    "kind": "DIVISION",
    "type": "COST",
    "unitMetricNumerator": {
      "operands": [{
        "type": "METRIC",
        "operandName": "Total Cost Marketing",
        "metricId": "total_cost_marketing",
        "multiplier": null
      }],
      "operators": []
    },
    "unitMetricDenominator": {
      "operands": [{
        "type": "METRIC",
        "operandName": "Total VM Count Marketing",
        "metricId": "total_vm_count_marketing",
        "multiplier": null
      }],
      "operators": []
    }
  },
  {
    "name": "Cost per VM for QA",
    "kind": "DIVISION",
    "type": "COST",
    "unitMetricNumerator": {
      "operands": [{
        "type": "METRIC",
        "operandName": "Total Cost QA",
        "metricId": "total_cost_qa",
        "multiplier": null
      }],
      "operators": []
    },
    "unitMetricDenominator": {
      "operands": [{
        "type": "METRIC",
        "operandName": "Total VM Count QA",
        "metricId": "total_vm_count_qa",
        "multiplier": null
      }],
      "operators": []
    }
  }
]
```

### 7. Cloud cost as percentage of revenue

Use `multiplier: 0.01` on denominator to express as percentage.

```json
{
  "name": "Cloud Cost % of Revenue",
  "kind": "DIVISION",
  "type": "PERCENTAGE",
  "unitMetricNumerator": {
    "operands": [{
      "type": "VIEW",
      "operandName": "cloudCost",
      "multiplier": null
    }],
    "operators": []
  },
  "unitMetricDenominator": {
    "operands": [{
      "type": "METRIC",
      "operandName": "Monthly Revenue",
      "metricId": "monthly_revenue",
      "multiplier": 0.01
    }],
    "operators": []
  }
}
```

### 8. DERIVED denominator — Cost per OpenAI inference

This is the UI shape for a VIEW numerator and a DERIVED denominator. Empty `filters` and `operators` arrays are valid, omitted multipliers default to 1.0, and `followViewFilters: false` uses the view's saved rules.

```json
{
  "kind": "DIVISION",
  "name": "Cost Per Inference (OpenAI)",
  "type": "COST",
  "followViewFilters": false,
  "unitMetricNumerator": {
    "operands": [{
      "type": "VIEW",
      "operandName": "numerator",
      "filters": []
    }],
    "operators": []
  },
  "unitMetricDenominator": {
    "operands": [{
      "type": "DERIVED",
      "metricId": "default_genai_openai_requests",
      "operandName": "denominator"
    }],
    "operators": []
  }
}
```

The denominator references the out-of-the-box DERIVED metric backed by `openaiNumModelRequests`; do not change it to METRIC or try to seed records for it.

---

## Unit Metric CRUD

### List existing metrics

```
harness_list({"resource_type": "unit_metric"})
```

### Create a new metric

Creating a metric writes data; show the user the identifier, name, aggregation and records first and wait for an explicit yes.

```
harness_create({
  "resource_type": "unit_metric",
  "body": {
    "metricIdentifier": "<lowercase_with_underscores>",
    "metricName": "<Display Name>",
    "description": "<what this metric represents>",
    "defaultAggregation": "AVG",
    "labels": {},
    "unitMetricRecords": [
      { "value": 150, "usageTimeStamp": "2026-04-01T00:00:00Z" },
      { "value": 152, "usageTimeStamp": "2026-04-02T00:00:00Z" }
    ]
  }
})
```

**Field-name caveat.** The Harness backend request DTO names the identifier and display name `metricIdentifier` / `metricName` (used above). The MCP server's declared body schema for `unit_metric` (same in the pinned 3.2.34 and in 3.2.44) lists them as `identifier` / `name` and rejects a body missing those. Call `harness_describe` with `resource_type: "unit_metric"` first and use the field names it reports. If the call fails with a missing or unknown field error naming the other pair, switch to that pair once and tell the user. This has not been exercised against a live account.

### Metric creation rules

- `metricIdentifier`: lowercase, hyphens/underscores only, unique per account
- `unitMetricRecords`: max 1000 records per request, max 365-day range, no duplicate timestamps
- `defaultAggregation`: AVG (default), MIN, or MAX (the backend also accepts SUM; the MCP schema lists only AVG, MIN, MAX)
- `labels`: max 128 entries, key/value max 256 chars
- Timestamps in ISO 8601 format
- Same-day records are overwritten (upsert/idempotent)

---

## Attaching unitMetricInfo to a Perspective

The perspective `PUT` API does a **full replace** — sending only `uuid` + `unitMetricInfo`
will wipe all other fields. Always echo back the entire perspective object.

### Procedure

1. Fetch the current perspective:
```
harness_get({"resource_type": "cost_perspective", "resource_id": "<perspective_id>"})
```
Confirm `viewType` is `CUSTOMER`. DEFAULT and SAMPLE perspectives are read-only; clone one first.

2. Add/replace the `unitMetricInfo` field on the response object.

3. Show the user the resulting unit cost formula and wait for an explicit yes, then send the full object back:
```
harness_update({
  "resource_type": "cost_perspective",
  "resource_id": "<perspective_id>",
  "body": {
    "uuid": "<perspective_id>",
    <... all other fields from GET response preserved as-is ...>,
    "unitMetricInfo": [ <constructed config> ]
  }
})
```

**CRITICAL — `uuid` MUST be in the body:** The `body` object MUST contain a `"uuid"` field matching `resource_id`. The API rejects requests without it.

**Do NOT drop fields:** Copy uuid, name, viewVersion, viewRules, viewTimeRange, dataSources,
viewVisualization, viewPreferences, viewType, viewState, folderId — everything returned by GET —
then add/replace `unitMetricInfo`. (Newer MCP server versions fill omitted fields from the existing perspective before the PUT; the pinned 3.2.34 does not, so always send them.)

---

## Common Use Cases

| Use Case | Numerator | Denominator Metric | Formula |
|----------|-----------|-------------------|---------|
| Cost per Developer | Total perspective cost (VIEW) | `developer_count` | Simple (Template 1) |
| Cost per Request | Total perspective cost (VIEW) | `api_request_count` | Simple (Template 1) |
| Cost per 1K Requests | Total perspective cost (VIEW) | `api_request_count` (×0.001) | Scale (Template 5) |
| EC2 Cost per Instance | EC2 filtered cost (VIEW) | `ec2_instance_count` | Filtered (Template 2) |
| Compute Cost per CPU Hour | EC2 + EKS cost (VIEW) | `total_cpu_hours` | Compound (Template 3) |
| Net Cost per Resource | Amortized - Savings (VIEW+METRIC) | `resource_count` | Net (Template 4) |
| Cloud % of Revenue | Total perspective cost (VIEW) | `monthly_revenue` (×0.01) | Percentage (Template 7) |
| Cost per VM per Team | Team cost metric (METRIC) | Team VM count (METRIC) | METRIC/METRIC (Template 6) |
| Cost per Flight | Total perspective cost (VIEW) | `flights_operated` | Simple (Template 1) |
| Cost per Camera | Total perspective cost (VIEW) | `camera_count` | Simple (Template 1) |
| Cost per OpenAI inference | Total view cost (VIEW) | `default_genai_openai_requests` (DERIVED) | Derived (Template 8) |

---

## Error Cases

| Error | Cause | Resolution |
|-------|-------|------------|
| 404 on metric | `metricId` doesn't exist | Create the metric first, then retry |
| 403 feature flag | `CCM_UNIT_COST_METRICS` not enabled | User must contact account admin |
| 403 permission | Missing `ccm_unitCost_edit` RBAC | User needs permission grant |
| Chart gaps | No metric data for some days | Ingest data covering the time range |
| Divide by zero | Metric value = 0 for a day | UI shows "—" — no API error |

---

## API Body Notes

- Use **camelCase** for all fields: `unitMetricInfo`, `unitMetricNumerator`, `operandName`, `metricId`
- `type`: `"COST"` for standard unit cost formulas, `"PERCENTAGE"` for ratio/percentage formulas
- `multiplier`: set to `null` for default (1.0). Only provide a numeric value when scaling (e.g., 0.001 for per-1K)
- `operators`: use `[]` for a single operand (`null` is also accepted). With multiple operands, provide exactly operands.length - 1 operators
- `filters`: omit it or send `[]` when the VIEW operand needs no extra filters; both are valid
- Multiple entries in `unitMetricInfo` array = multiple unit cost rows on the same perspective
- Numerator and denominator support VIEW, METRIC, and DERIVED operands. Use METRIC for stored MANUAL metrics and DERIVED for computed metrics
- `followViewFilters`: omit or set `false` to use saved view rules; set `true` only when the metric should follow the current Cost Explorer filters
