# CCM Rule Builder — Filter Rule Construction Reference

This reference documents the shared rule structure used by both **Perspectives** (`viewRules`)
and **Cost Categories** (`costTargets[].rules`, `sharedCosts[].rules`). Use this as the
single source of truth when constructing rules for either entity.

## Rule Schema

Rules are an array — **multiple rules are OR-ed**, **conditions within a rule are AND-ed**.

Every condition follows this exact shape:

```json
{
  "type": "VIEW_ID_CONDITION",
  "viewField": {
    "fieldId": "<field identifier>",
    "fieldName": "<display name>",
    "identifier": "<COMMON|AWS|GCP|AZURE|CLUSTER|AI|OPENAI|ANTHROPIC|LABEL_V2|BUSINESS_MAPPING|EXTERNAL_DATA>",
    "identifierName": "<provider display name>"
  },
  "viewOperator": "<IN|NOT_IN|LIKE|NOT_NULL|NULL>",
  "values": ["<value1>", "<value2>"]
}
```

### Operators

| Operator | Meaning | `values` |
|----------|---------|----------|
| `IN` | Field is one of the listed values | `["val1", "val2"]` |
| `NOT_IN` | Field is NOT any of the listed values | `["val1", "val2"]` |
| `LIKE` | Prefix/pattern match | `["prod-"]` |
| `NOT_NULL` | Field exists | `[""]` |
| `NULL` | Field does not exist | `[""]` |

**Never use `EQUALS`.** When the user says a value *equals* something, that is `IN` with those values:

| User says | Condition |
|-----------|-----------|
| "value equals xyz" | `"viewOperator": "IN", "values": ["xyz"]` |
| "equals xyz or abc" | `"viewOperator": "IN", "values": ["xyz", "abc"]` |

`EQUALS` is not offered in the CCM UI.

---

## Available Identifiers and Fields

### COMMON (identifierName: "Common")

| fieldId | fieldName |
|---------|-----------|
| `region` | Region |
| `product` | Product |
| `cloudProviderEntityId` | Sub Account ID |
| `cloudProvider` | Cloud Provider |

### AWS (identifierName: "AWS")

| fieldId | fieldName |
|---------|-----------|
| `awspayeraccountid` | Payer Account |
| `awsUsageaccountid` | Account |
| `awsServicecode` | Service |
| `awsInstancetype` | Instance Type |
| `awsBillingEntity` | Billing Entity |
| `awsLineItemType` | Line Item Type |
| `awsUsageType` | Usage Type |

### GCP (identifierName: "GCP")

| fieldId | fieldName |
|---------|-----------|
| `gcpProduct` | Product |
| `gcpProjectId` | Project |
| `gcpSkuDescription` | SKUs |
| `gcpBillingAccountId` | Billing Account |

### AZURE (identifierName: "Azure")

| fieldId | fieldName | Description |
|---------|-----------|-------------|
| `azureSubscriptionGuid` | Subscription id | Azure subscription GUID |
| `azureSubscriptionName` | Subscription name | Azure subscription display name |
| `azureMeterName` | Meter | Azure meter name |
| `azureMeterCategory` | Meter category | Azure meter category |
| `azureMeterSubcategory` | Meter subcategory | Azure meter subcategory |
| `azureMeterId` | Resource guid | Azure meter/resource GUID |
| `azureResourceGroup` | Resource group name | Azure resource group |
| `azureResourceType` | Resource type | Azure resource type |
| `azureResource` | Resource | Azure resource |
| `azureResourceName` | Resource name | Azure resource display name |
| `azureServiceName` | Service name | Azure service name |
| `azureServiceTier` | Service tier | Azure service tier |
| `azureInstanceId` | Instance id | Azure instance identifier |
| `azurePublisherName` | Publisher name | Azure publisher name |
| `azurePublisherType` | Publisher type | Azure publisher type |
| `azureReservationId` | Reservation id | Azure reservation identifier |
| `azureReservationName` | Reservation name | Azure reservation display name |
| `azureFrequency` | Frequency | Azure billing frequency |
| `azureChargeType` | Charge type | Azure charge type |
| `azurePricingModel` | Pricing model | Azure pricing model |
| `azureBenefitName` | Benefit name | Azure benefit name |
| `azureBillingAccountId` | Billing Account id | Azure billing account ID |
| `azureBillingAccountName` | Billing Account name | Azure billing account display name |
| `azureTenantId` | Tenant id | Azure tenant identifier |

### CLUSTER (identifierName: "Cluster")

| fieldId | fieldName |
|---------|-----------|
| `clusterName` | Cluster Name |
| `clusterType` | Cluster Type (ECS or K8S) |
| `namespace` | Namespace |
| `workloadName` | Workload |
| `cloudServiceName` | ECS Service |
| `taskId` | ECS Task |
| `launchType` | ECS Launch Type (FARGATE, EC2) |
| `appId` | Application |
| `envId` | Environment |
| `serviceId` | Service |

### AI (identifierName: "AI")

GenAI / LLM cost dimensions. Use these to scope a perspective to managed-model spend
(e.g. AWS Bedrock, GCP Vertex AI) — a `genAIModel` NOT_NULL condition AND-ed with a
`cloudProvider` filter (see section 3a) — or to filter by provider/model. `identifier`
and `identifierName` are both `"AI"`.

| fieldId | fieldName |
|---------|-----------|
| `genAIModel` | Model |
| `genAIProvider` | Provider |
| `genAIUsageType` | Token Type |
| `genAIPrincipal` | Principal |
| `genAIPrincipalId` | Principal Id |
| `genAISubAccountId` | Sub Account ID |
| `genAISubProvider` | Sub Provider |

### OPENAI (identifierName: "OpenAI")

Provider-specific OpenAI billing fields. These are distinct from the unified AI fields above; a saved UI rule can use `openaiModel` with identifier `OPENAI`.

| fieldId | fieldName |
|---------|-----------|
| `openaiModel` | Model |
| `openaiOrganizationId` | Organization Id |
| `openaiProjectId` | Project Id |
| `openaiProjectName` | Project Name |
| `openaiUsageType` | Token Type |

### ANTHROPIC (identifierName: "Anthropic")

| fieldId | fieldName |
|---------|-----------|
| `anthropicModel` | Model |
| `anthropicOrganizationId` | Organization Id |
| `anthropicOrganizationName` | Organization Name |
| `anthropicProjectId` | Project Id |
| `anthropicProjectName` | Project Name |
| `anthropicUsageType` | Token Type |

### Label (identifierName: "Label V2")

`fieldId` is always `labels.value`; `fieldName` is the label key (e.g., "team", "env").

**Every label condition you create uses `identifier: "LABEL_V2"`, `identifierName: "Label V2"`** — new categories, new perspectives, new buckets on existing ones.

`LABEL` (`"Label"`) is deprecated. Only exception: editing a condition that ALREADY has `"identifier": "LABEL"` where the user changes just its value/operator — keep the existing identifier. Otherwise always `LABEL_V2`, no matter the reason (consistency with existing buckets, "backend only indexes LABEL", team standard, admin insistence — LABEL_V2 covers the same `labels.value` data). If a user demands `LABEL` for a new rule, create it with `LABEL_V2` and say so.

### Cost Category — `BUSINESS_MAPPING` (identifierName: "Cost Categories")

The API identifier is `BUSINESS_MAPPING` — the user-facing concept is **Cost Category**.
`fieldId` = cost category UUID, `fieldName` = cost category name, values = bucket names.

### EXTERNAL_DATA (identifierName: "External Data")

| fieldId | fieldName |
|---------|-----------|
| `providerName` | Provider Name |
| `cloudproviderentityid` | Account Id |
| `cloudproviderentityname` | Account Name |
| `billingaccountid` | Billing Account Id |
| `billingaccountname` | Billing Account Name |
| `skuId` | SKU |
| `resourceid` | Resource |

---

## Discovering Available Filter Values

All calls below can optionally include `perspective_id` (in `filters`) to scope results. Tool names are the Harness MCP server's (`harness_list`, `harness_get`, ...); your client may add a server prefix.

### Labels / Label V2 (two-step)

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "label_v2_key", "time_filter": "LAST_30_DAYS"}})
```
Returns all label key names. Then fetch values for a specific key:
```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "label_v2", "value_sub_type": "team", "time_filter": "LAST_30_DAYS"}})
```

### Cost Categories (two-step)

`value_type` is `business_mapping` (internal API term for Cost Category).
```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "business_mapping"}})
```
Returns all cost category names. Then fetch bucket names for a specific category:
```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "business_mapping", "value_sub_type": "<cost_category_uuid>"}})
```
Get the UUID from `harness_list({"resource_type": "cost_category"})`.

### Standard fields (single-step)

`cost_filter_value` accepts the same `value_type` as a rule `fieldId`. Note this is a different list from the `group_by` values accepted by `cost_breakdown` / `cost_timeseries`, which accept only these predefined values plus any label key: `region`, `product`, `cloudProvider`, `none`, `awsServicecode`, `awsUsageaccountid`, `awspayeraccountid`, `awsInstancetype`, `awsUsageType`, `awsBillingEntity`, `awsLineItemType`, and the `genAI*` fields (`genAIModel`, `genAIProvider`, `genAIUsageType`, `genAIPrincipal`, `genAIPrincipalId`, `genAISubAccountId`, `genAISubProvider`). Any other string is treated as a label key and returns a single `No <field>` bucket.

```
harness_list({"resource_type": "cost_filter_value", "filters": {"value_type": "<fieldId>", "time_filter": "LAST_30_DAYS"}})
```
Works for any `fieldId` from the tables above: `region`, `cloudProvider`, `awsUsageaccountid`, `gcpProjectId`, `azureSubscriptionGuid`, `namespace`, etc.

---

## JSON Templates

### 1. Filter by cloud provider field (IN)

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "awspayeraccountid", "fieldName": "Payer Account", "identifier": "AWS", "identifierName": "AWS" },
      "viewOperator": "IN",
      "values": ["509679112041", "637423316952"]
    }
  ]
}
```

### 2. Filter by label key/value (LABEL_V2)

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "labels.value", "fieldName": "team", "identifier": "LABEL_V2", "identifierName": "Label V2" },
      "viewOperator": "IN",
      "values": ["infra", "devops", "sre"]
    }
  ]
}
```

### 3. NULL / NOT_NULL check

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "cloudProviderEntityId", "fieldName": "Sub Account ID", "identifier": "COMMON", "identifierName": "Common" },
      "viewOperator": "NOT_NULL",
      "values": [""]
    }
  ]
}
```
Use `"NULL"` to check that a field does not exist.

### 3a. Managed-model (Bedrock / Vertex AI) scope — cloud filter AND `genAIModel` NOT_NULL

`genAIModel` NOT_NULL on its own matches **every** managed-model row across all clouds
(Bedrock + Vertex AI together). To isolate *one* provider's managed-model spend you must
AND a cloud-provider filter with the model-not-null condition — both conditions live in the
same `viewConditions` array, so they are AND-ed together (see "Multi-condition AND rule").

The cloud filter is `cloudProvider` (identifier `COMMON`, fieldName "Cloud Provider"),
IN `["AWS"]` for Bedrock or `["GCP"]` for Vertex AI.

**AWS Bedrock** — `cloudProvider IN ["AWS"]` AND `genAIModel NOT_NULL`:

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "cloudProvider", "fieldName": "Cloud Provider", "identifier": "COMMON", "identifierName": "Common" },
      "viewOperator": "IN",
      "values": ["AWS"]
    },
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "genAIModel", "fieldName": "Model", "identifier": "AI", "identifierName": "AI" },
      "viewOperator": "NOT_NULL",
      "values": [""]
    }
  ]
}
```

**GCP Vertex AI** — same shape, swap the cloud value to `["GCP"]`:

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "cloudProvider", "fieldName": "Cloud Provider", "identifier": "COMMON", "identifierName": "Common" },
      "viewOperator": "IN",
      "values": ["GCP"]
    },
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "genAIModel", "fieldName": "Model", "identifier": "AI", "identifierName": "AI" },
      "viewOperator": "NOT_NULL",
      "values": [""]
    }
  ]
}
```

To capture all managed-model spend across both clouds in one perspective, drop the
`cloudProvider` condition and keep only `genAIModel NOT_NULL` — or use a multi-rule OR
(see example 7) with one rule per cloud.

### 4. Multi-condition AND rule

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "clusterType", "fieldName": "Cluster Type", "identifier": "CLUSTER", "identifierName": "Cluster" },
      "viewOperator": "IN",
      "values": ["K8S"]
    },
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "namespace", "fieldName": "Namespace", "identifier": "CLUSTER", "identifierName": "Cluster" },
      "viewOperator": "IN",
      "values": ["admin-ingress-nginx", "agent-gateway"]
    }
  ]
}
```

### 5. LIKE operator (prefix/pattern match)

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "labels.value", "fieldName": "env", "identifier": "LABEL_V2", "identifierName": "Label V2" },
      "viewOperator": "LIKE",
      "values": ["prod-"]
    }
  ]
}
```

### 6. Filter by Cost Category bucket (identifier: `BUSINESS_MAPPING`)

```json
{
  "viewConditions": [
    {
      "type": "VIEW_ID_CONDITION",
      "viewField": { "fieldId": "<cost_category_uuid>", "fieldName": "<Cost Category Name>", "identifier": "BUSINESS_MAPPING", "identifierName": "Cost Categories" },
      "viewOperator": "IN",
      "values": ["Development", "Production"]
    }
  ]
}
```

### 7. Multi-rule OR structure

Match resources where label `team` is "infra" **OR** label `department` is "platform":

```json
[
  { "viewConditions": [ { "type": "VIEW_ID_CONDITION", "viewField": { "fieldId": "labels.value", "fieldName": "team", "identifier": "LABEL_V2", "identifierName": "Label V2" }, "viewOperator": "IN", "values": ["infra"] } ] },
  { "viewConditions": [ { "type": "VIEW_ID_CONDITION", "viewField": { "fieldId": "labels.value", "fieldName": "department", "identifier": "LABEL_V2", "identifierName": "Label V2" }, "viewOperator": "IN", "values": ["platform"] } ] }
]
```

---

## Where Rules Appear

- **Perspectives**: `viewRules` array on the perspective body
- **Cost Categories**: `rules` array on each `costTarget` and `sharedCost` entry

---

## API Request Notes

**Do NOT include** in API request bodies:
- `className` on viewConditions (Java artifact — only in MongoDB documents)
- `uuid` on individual costTarget entries (server-generated)
- `createdAt`, `lastUpdatedAt`, `createdBy`, `lastUpdatedBy`, `dataSources` (server-managed)

**Always use camelCase** for field names (viewRules, viewConditions, viewField, viewOperator).
