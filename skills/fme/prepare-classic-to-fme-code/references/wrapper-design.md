# Wrapper Design

Design rules for the app-owned flag wrapper, the evaluation contract both adapters follow, and how the runtime class changes the design. Describe the design to the user in the app's own language and idioms; do not paste a template from another language. Verify all SDK calls against installed versions, using the links in [classic-vs-fme.md](classic-vs-fme.md#documentation-to-read-at-run-time).

## Shape

A thin, app-owned module behind one interface. Call sites depend only on the interface.

- **Typed evaluation methods** for boolean, string, number and structured values, each taking the flag name, the subject and the call-site default. Mirror the calls the app makes to Classic today so call sites change as little as possible.
- **Call shape follows the app.** Keep synchronous call sites synchronous and asynchronous ones asynchronous. Do not force one on the other; if an SDK needs readiness, the wrapper owns it (see Lifecycle).
- **Subject**: the identity key, plus the traffic type and attributes FME needs. Resolve identity in one place. On servers pass the subject on each call; never keep request identity on a shared client.
- **Lifecycle**: an initialize step and a shutdown step driven by the application's own lifecycle, never per request.
- **One per-flag contract module**: flag name, value type, treatment-to-value map, config shape. Defaults stay at the call site. Keep this module the only place that knows treatment names.
- Optional, only if asked: exposing the raw treatment, or hooks for logging and metrics. Do not build a plugin framework or guess future needs.

## Adapters

One adapter per provider, each implementing the same interface and the [evaluation contract](#evaluation-contract). An adapter owns its SDK's client creation, readiness, evaluation, attribute passing and shutdown, and nothing else. Adapters contain no business logic and never call each other.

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

## Evaluation contract

How the wrapper turns an SDK answer into the typed value the app asked for. It is the same for both adapters, so the app sees identical behavior whichever provider is selected.

### Principles

1. The caller supplies a typed default, as Classic call sites already do. The default is the app's failure fallback.
2. A provider failure never becomes a valid variation. `control`, unknown treatments, unmapped values, not-ready, errors and malformed config all return the call-site default.
3. Valid falsy values survive: `false`, `0` and an empty string are real answers when the contract allows them.
4. Never use string truthiness. A non-empty treatment string is not "on".
5. Keep the FME default treatment separate from the app's default. The FME adapter must not configure SDK-level fallback treatments: the SDK would then return a treatment instead of `control`, and the wrapper could not tell a failure from a live evaluation.

### Mapping by Classic variation type

| Classic call | FME adapter does | Failure handling |
|---|---|---|
| Boolean | Evaluate the treatment; map the confirmed on and off names to `true` and `false` explicitly | Any other treatment, including `control`: call-site default |
| String or multivariate | Map each known treatment name to the existing value. A treatment name is not necessarily the value | Unmapped name or `control`: call-site default |
| Number | Treatment name map, or a number carried in the treatment config; validate type and range | Missing or non-numeric: call-site default |
| JSON or structured | Evaluate with the config-returning call; parse and validate the config against the app's schema | Missing, unparsable or invalid: call-site default |

The treatment-to-value map lives in the per-flag contract module described in [Shape](#shape). Treatment names are case-sensitive; read them from the owner or the tests, never guess. Classic returns the call default on a type mismatch; the FME adapter must do the same on a mismatch between the mapped value and the requested type.

### Recording degraded evaluations

Every default served because of `control`, an unmapped value, not-ready, an error or bad config is recorded with the app's existing logging or metrics: flag name, provider, reason. Never record SDK keys, subject identifiers or attribute values. Track the rate; it is the main cutover health signal.

### Details that differ per SDK

Confirm in the installed SDK docs rather than assuming: whether evaluation is synchronous or asynchronous and when it becomes ready, how a bounded startup wait is expressed, whether fallback treatments are configurable and from which version, how the config-returning call is named, and how evaluation with attributes is passed. See [classic-vs-fme.md](classic-vs-fme.md) for the documentation links.

## Runtime classes

Choose SDKs by runtime class, not by language alone. An app can span several classes (a server-rendered web app is a server plus a browser). Confirm SDK specifics in the current docs.

### Long-lived server

- One SDK client or factory per configured environment, created at startup and shut down with the application. Never one per request.
- Server-side SDK key. Pass the subject (key, traffic type, attributes) on each evaluation; do not keep request identity on the shared client.
- Bounded startup wait: wait for ready up to a limit, then serve call-site defaults and record them rather than blocking the process forever.
- Evaluate at the point of use, not for every flag at the start of a request.

### Serverless and short-lived

- Initialization cost recurs per cold start: create the client outside the handler, reuse it across invocations, and keep the bounded ready wait short.
- Make sure pending impressions and events are flushed before the runtime freezes, if the SDK requires it.
- The provider key is read at cold start; a flip takes effect as instances recycle, so plan rollback latency accordingly.

### Browser, with or without server rendering

- Client-side SDK key only. A server key never appears in a bundle or a server-rendered payload.
- Inspect both halves of a server-rendered app. The provider must come from server-supplied runtime config so the server-rendered output and the hydrated client use the same provider.
- Bind the SDK to the intended identity. On login, logout or account switch use the SDK's supported identity transition or replace the client; never render the previous identity's result while waiting. Subscribe to readiness and updates as needed and clean up clients and listeners at the right lifecycle boundary.
- Client-side flags are not authorization: enforce access on the server. Do not send sensitive attributes to a public client.
- Lazy-load the unselected SDK so it stays out of the initial bundle and makes no requests unless selected.

### Mobile

- Client-side SDK key. The binary ships both adapters in interoperable mode, so account for binary size.
- A server-side flip does not reach installed apps. Read the provider from remote configuration before SDK initialization, or gate the change on a release. Old versions keep using Classic.
- Identity changes follow the same rules as browsers.

### Any class

- Use the application's configuration and secret mechanisms. Never print, request or hardcode a key.
- Test identity switches and the readiness gap on clients, and identity isolation under concurrency on servers.
