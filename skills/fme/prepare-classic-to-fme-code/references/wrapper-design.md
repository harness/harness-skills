# Wrapper Design

Design rules for the app-owned flag wrapper. Describe the design to the user in the app's own language and idioms; do not paste a template from another language. Verify all SDK calls against installed versions.

## Shape

A thin, app-owned module behind one interface. Call sites depend only on the interface.

- **Typed evaluation methods** for boolean, string, number and structured values, each taking the flag name, the subject and the call-site default. Mirror the calls the app makes to Classic today so call sites change as little as possible.
- **Call shape follows the app.** Keep synchronous call sites synchronous and asynchronous ones asynchronous. Do not force one on the other; if an SDK needs readiness, the wrapper owns it (see Lifecycle).
- **Subject**: the identity key, plus the traffic type and attributes FME needs. Resolve identity in one place. On servers pass the subject on each call; never keep request identity on a shared client.
- **Lifecycle**: an initialize step and a shutdown step driven by the application's own lifecycle, never per request.
- **One per-flag contract module**: flag name, value type, treatment-to-value map, config shape. Defaults stay at the call site. Keep this module the only place that knows treatment names.
- Optional, only if asked: exposing the raw treatment, or hooks for logging and metrics. Do not build a plugin framework or guess future needs.

## Adapters

One adapter per provider, each implementing the same interface and the [evaluation contract](evaluation-contract.md). An adapter owns its SDK's client creation, readiness, evaluation, attribute passing and shutdown, and nothing else. Adapters contain no business logic and never call each other.

## Provider key (interoperable mode)

- A single configuration value names the provider, for example Classic or FME. It is **explicit in every environment and has no default.** A missing, empty or unknown value fails at startup with a clear message.
- The key is read once at initialization. After initialization the wrapper uses the selected adapter only; there is no per-call switching and **no failover** to the other provider if the selected one is unhealthy (serve the call-site default and record it).
- Only the selected adapter is initialized. Load the unselected SDK lazily or not at all, so it makes no network calls and adds no weight to a web bundle.
- Log the resolved provider once at startup and tag telemetry with it. Never log keys or identities.
- Each provider has its own SDK key (server and client keys are different types, and a Classic key is not an FME key). Supply both through the app's existing secret mechanism per environment. Only the selected provider's key is required to start.
- The key's name and delivery mechanism follow the app's configuration conventions; agree them in the design approval.

## Direct mode

Same interface and contract module with only the FME adapter and no provider key. It is still a wrapper: no call site imports an SDK.

## Existing wrapper

Extend it. Put the provider selection and the second adapter behind its current interface, preserve its public contract, and reuse its tests. Do not introduce a parallel abstraction. If two independent wrappers exist, ask which is canonical.

## Do not build

Failover, dual evaluation or shadow evaluation in production, evaluate-everything-at-login, caching layers that change SDK freshness, or a universal cross-app framework.
