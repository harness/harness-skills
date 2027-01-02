# Cutover Runbook (interoperable mode)

What the team does after the wrapper ships, to move each environment from Classic to FME by configuration. Adapt it to the app and hand it over; this skill never flips an environment. Removing Classic afterwards is a separate item customers do whenever they choose and is not covered here.

## Preconditions the owner confirms

- The provider key is set explicitly in every environment, currently to Classic, and the release carrying the wrapper is deployed everywhere.
- The FME flags used by the code exist in the target FME environment under the same names, with the intended treatments. This skill does not check or create them.
- An FME SDK key of the right type exists for the target environment in the app's secret store.
- The FME SDK versions in use meet the minimums the flags rely on.
- Flags that are mid-rollout (partial percentages) are listed. Bucketing differs between systems, so their users can change treatment at the flip. Decide per flag: move to 0 or 100 first, target explicit cohorts, or accept and announce.

## Gate before flipping an environment

1. The shared contract suite and both adapter suites pass in CI.
2. Non-production dark run: a throwaway script or test outside the wrapper and the request path (the wrapper itself never evaluates both providers) evaluates a fixed corpus of subjects and flags against both providers and compares typed decisions. Differences are explained or accepted by the owner. Do not shadow-evaluate with real keys in production: it creates impressions for exposures users never had.
3. The guide's no-op flag check passes in the target environment: the SDK key is valid, the SDK reaches ready in acceptable time, and streaming or polling works through any proxy. See the validate-SDK-setup page linked in [concept-mapping.md](concept-mapping.md).
4. Rollback has been drilled in a non-production environment and its real latency is known.

## Flip

- Lowest environment first, then each higher one. Within an environment with many instances, flip by ring (canary, partial, all); allow the mixed state only for flags where the two providers are known to agree.
- The flip is a configuration change to the provider key followed by a restart, because the choice is made at initialization.
- Watch, for an agreed bake time: SDK ready time, degraded-evaluation rate (`control`, unmapped, fallback), error rates and the app's own KPIs. A rising degraded rate is the signal to roll back.

## Rollback

Set the provider key back to Classic and restart. State the expected duration up front; it is not instant. Keep Classic keys and configuration valid for as long as rollback must remain possible.

## Browser and mobile

- Browsers read the provider from server-supplied runtime config, never from a build-time constant, so client and server cannot disagree.
- A mobile binary cannot be flipped by server config alone. Read the provider from remote configuration before SDK initialization, or accept a release-gated flip. Old app versions stay on Classic, so keep Classic working until the minimum supported app version has moved on.
- Long-lived client sessions keep their provider until restart.

## Report back

Per environment: date flipped, ring order, bake time, degraded-evaluation rate before and after, any flags handled specially, and the rollback drill result.
