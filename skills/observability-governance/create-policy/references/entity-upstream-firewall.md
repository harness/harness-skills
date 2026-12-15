# Upstream Firewall Policies

## Package: `upstreamFirewall`
## Policy set: type `upstreamProxy`, action `onEvaluation`
## Root path: `input` (array of packages at root level)

Users call this the Dependency Firewall or Upstream Firewall. The policy set type is always `upstreamProxy` (see [policy-set-types.md](policy-set-types.md)).

## Input Schema

The input is an **array of package objects** at the root level:

```
input[i].purl                                        # package URL, e.g. "pkg:npm/react@17.2.3"; also the display name
input[i].licenses[j]                                 # license strings, e.g. "MIT"
input[i].cves[j].id                                  # "CVE-2022-12345"
input[i].cves[j].description
input[i].cves[j].impact.base_score                   # number, e.g. 9.8
input[i].cves[j].impact.base_severity                # "CRITICAL", "HIGH", "MEDIUM", "LOW"
input[i].cves[j].impact.cvss_version                 # "3.1"
input[i].cves[j].impact.cvss_type                    # "CVSSv3"
input[i].cves[j].impact.vector_string
input[i].cves[j].published_date
input[i].cves[j].last_modified_date
input[i].cves[j].reference_identifiers[k].id         # URL
input[i].cves[j].reference_identifiers[k].type       # "NVD", "ADVISORY"
input[i].current_version_release_date                # epoch milliseconds as a string, e.g. "1760546690000"
input[i].latest_version_release_date
input[i].critical_vulnerabilities                    # counts are strings, e.g. "1"; use to_number
input[i].high_vulnerabilities
input[i].medium_vulnerabilities
input[i].low_vulnerabilities
input[i].info_vulnerabilities
input[i].ossRiskLevel                                # e.g. "OUTDATED", "EOL"
input[i].eolRiskScore                                # number or null
input[i].is_malicious                                # boolean
input[i].malicious_source
input[i].malicious_package_reports[k].summary        # may be missing; read with object.get
input[i].abandoned                                   # boolean
input[i].squatted_package                            # string, "" when not squatted
```

There are no `name`, `version`, `package_manager`, `release_date`, or `oss_risk` fields. Use `purl` to name the package.

Sample-data caveats:
- Some policy-mgmt samples show release dates as ISO dates (`"2021-03-22"`) instead of epoch milliseconds. `to_number` fails on an ISO date and the rule silently does not match, so confirm the format with a dry run.
- One sample spells the risk fields `oss_risk_level` and `eol_risk_score`. The official example reads `ossRiskLevel` and `eolRiskScore`; confirm with a dry run.

## Output Contract

Every official firewall policy ends with a `#### DO NOT CHANGE THE FOLLOWING SCRIPT ####` block. Keep that shape; the firewall UI reads it.

- `deny` is built from `violations`: `deny contains msg if { item := violations[i]; msg := item.message }`.
- Each `violations` entry is an object with a `message` (the malicious-package example uses `Reason` instead) plus display keys such as `Category`, `CVE ID`, or `Blocked License`.
- Name the package (`purl`) in every message.
- Only edit the configuration above the marker (thresholds, lists). Write new logic in the same shape.

## Example 1: CVSS threshold

Blocks CVEs with a base score above a threshold and reports the first match. The full v1 and v0 source with a sample input is in [paired-examples.md](paired-examples.md#upstream-firewall).

## Example 2: License allow list

**Scenario:** Block packages whose licenses are not on the allow list. `~` entries are regular expressions. Source: policy-mgmt `examples/upstream-firewall-license-policy`.

```rego
package upstreamFirewall

import rego.v1

allowed_licenses_list := [
	{"license": {
		"value": "MIT",
		"operator": "==",
	}},
	{"license": {
		"value": ".*Apache.*",
		"operator": "~",
	}},
	{"license": {
		"value": ".*eclipse.*",
		"operator": "~",
	}},
]

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####
allowed_licenses := {x | x := allowed_licenses_list[_]}

allowed_license_values := [x | x := allowed_licenses_list[_].license.value]

deny contains msg if {
	item := violations[i]
	msg := item.message
}

violations contains v if {
	res := input[i]
	lic := res.licenses[j]
	not is_license_allowed(lic)
	v := {
		"Blocked License": lic,
		"Category": "License",
		"Allowed Licenses": allowed_license_values,
		"message": sprintf("License '%s' is not allowed for package '%s'", [lic, res.purl]),
	}
}

license_matches(lic, allowed) if {
	allowed.license.operator == "=="
	lic == allowed.license.value
}

license_matches(lic, allowed) if {
	allowed.license.operator == "~"
	regex.match(allowed.license.value, lic)
}

is_license_allowed(lic) if {
	some allowed in allowed_licenses
	license_matches(lic, allowed)
}
```

## Example 3: Malicious package

**Scenario:** Block packages flagged as malicious. This example uses `Reason` instead of `message`. Source: policy-mgmt `examples/upstream-firewall-malicious-package`.

```rego
package upstreamFirewall

import rego.v1

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny contains msg if {
	item := violations[i]
	msg := item.Reason
}

violations contains v if {
	res := input[i]
	res.is_malicious == true

	report_summary := get_malicious_summary(res)

	v := {
		"Blocked Package": res.purl,
		"Category": "MaliciousPackage",
		"Reason": sprintf(
			"Package '%s' is marked as malicious. %s",
			[res.purl, report_summary],
		),
	}
}

# Use report summary if available
get_malicious_summary(res) := summary if {
	reports := object.get(res, "malicious_package_reports", [])
	count(reports) > 0

	first := reports[0]
	summary := object.get(first, "summary", "")

	summary != ""
	summary != null
}

# Fallback generic message
get_malicious_summary(res) := "No additional malicious package report details are available." if {
	reports := object.get(res, "malicious_package_reports", [])
	count(reports) == 0
}
```

## Example 4: OSS risk level

**Scenario:** Block packages with a given OSS risk level. Source: policy-mgmt `examples/upstream-firewall-oss-risk-level`.

```rego
package upstreamFirewall

import rego.v1

blocked_risk_level := "OUTDATED"

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny contains msg if {
	item := violations[i]
	msg := item.message
}

violations contains v if {
	res := input[i]
	risk_level := res.ossRiskLevel
	risk_level == blocked_risk_level
	risk_score := object.get(res, "eolRiskScore", null)
	v := {
		"OssRiskLevel": risk_level,
		"OssRiskScore": risk_score,
		"Category": "OssRiskLevel",
		"message": sprintf(
			"Package '%s' is marked as OUTDATED",
			[res.purl],
		),
	}
}
```

## Example 5: Minimum package age

**Scenario:** Block versions published fewer than N days ago. Expects `current_version_release_date` in epoch milliseconds. Source: policy-mgmt `examples/upstream-firewall-package-age`.

```rego
package upstreamFirewall

import rego.v1

min_package_age_days := 30

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny contains msg if {
	item := violations[i]
	msg := item.message
}

violations contains v if {
	res := input[i]

	published_ms := to_number(res.current_version_release_date)
	published_ns := published_ms * 1000000

	now_ns := time.now_ns()
	age_days := ((((now_ns - published_ns) / 1000000000) / 60) / 60) / 24

	age_days < min_package_age_days

	v := {
		"Published On": published_ms,
		"Policy Age Threshold": min_package_age_days,
		"Category": "Package Age Violation",
		"message": sprintf(
			"Package '%s' age %v days is less than threshold %v days (published on %v)",
			[res.purl, age_days, min_package_age_days, published_ms],
		),
	}
}
```
