---
name: onboard-artifact-registry
description: >-
  Orchestrate first-time onboarding to Harness Artifact Registry (AR) for one or more package
  formats (Docker, Helm, Maven, npm, PyPI, generic). Confirms scope, checks the customer's local
  package-manager clients, recommends and confirms an upstream+virtual topology, and requires an
  existing or newly self-created PAT from the user before producing client config. Delegates actual
  registry/policy creation to manage-artifacts and never duplicates its API calls. Use when asked to
  onboard a team or project onto Artifact Registry, set up a registry for the first time, get push/pull
  working end to end, or connect a package manager to AR. Do NOT use for ongoing registry
  configuration once a working registry exists (manage-artifacts), or for moving existing artifacts
  off another registry vendor (migrate-artifacts). Trigger phrases: onboard artifact registry,
  set up artifact registry, first time AR setup, connect npm/docker/maven/pypi to Harness,
  get push pull working, new registry onboarding.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: First-time AR onboarding - scope, topology, token handoff, client config, smoke test
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2) plus local shell access to the package-manager CLIs being onboarded
---

# Onboard Artifact Registry

Sequence a new team or project's first end-to-end Artifact Registry setup: confirm scope, check
package-manager prerequisites, agree a registry topology, get a token from the user, delegate creation
to `manage-artifacts`, hand back working client config, then prove push/pull actually works. This skill
orchestrates and verifies; it does not re-implement registry or policy creation — that lives entirely
in [manage-artifacts](../manage-artifacts/SKILL.md).

## Instructions

### Phase 1: Scope and package formats

Follow [scope-establishment.md](../../../references/scope-establishment.md) to confirm account/org/project.
Ask which package formats are needed (Docker, Helm, Maven, npm, PyPI, generic, ...) — do not assume one.
Establish MCP transport per [mcp-setup.md](../../../references/mcp-setup.md).

### Phase 2: Package-manager prerequisites

For each format selected, check whether the client is installed and new enough to support token-based
auth against a private registry (`docker --version`, `npm --version`, `mvn --version`, `pip --version`,
`helm version`). If a client is missing or too old, give the install command for the detected OS
(`brew`/`apt`/`choco`) or link the vendor's official installer — do not attempt to install anything
without the user's confirmation, since that touches their machine outside this skill's scope. Do not
proceed to Phase 6 client config for a format whose client check failed; surface the gap instead. For
`generic` artifacts there is no standard CLI to version-check — skip this step for that format and go
straight to Phase 6, which uses plain HTTP (`curl`) instead of a package-manager client.

### Phase 3: Topology decision (best practice)

State the pattern before anything is created: an **upstream** registry caches one external source
(Docker Hub, npmjs, PyPI, Maven Central, ...); a **virtual** registry sits in front of it; every client
points at the virtual registry, never at the upstream directly or at a bare private registry a virtual
isn't fronting. Ask which case applies per format:

- Public packages only → virtual + upstream (proxy/cache).
- Private packages only → virtual, no upstream.
- Both → one virtual aggregating an upstream plus privately published artifacts.

Recommend the virtual+upstream combination as the default for any format with a public upstream, since
it gets proxy caching for free with no extra client-side configuration. Record the agreed topology per
format; this drives Phase 5.

### Phase 4: Token — never create one for the user

Follow [token-secret-handoff.md](../../../references/token-secret-handoff.md) for the full
non-negotiable boundary and refusal wording. Specific to this skill: the user may supply an existing
token that already has the scopes needed to create registries and push/pull, or create a new one
themselves. Do not continue to Phase 5 or 6 until the user has provided a token (or, once stored, its
secret identifier).

### Phase 5: Delegate registry creation

Load [manage-artifacts](../manage-artifacts/SKILL.md) with the confirmed scope, the package formats, and
the topology agreed in Phase 3 (which registries need an upstream, which are virtual-only). It owns the
actual `harness_create` calls, RBAC and any first-pass security scanning defaults. Do not call
`harness_create` for a registry resource directly from this skill. Carry the returned registry
identifiers and endpoints forward; do not re-derive them.

### Phase 6: Client configuration

Using the token from Phase 4 and the **virtual** registry endpoint(s) returned by Phase 5, produce the
exact client config per format:

- Docker: `docker login <virtual-registry-host>` using the token as the password.
- npm: `.npmrc` scoped registry line pointing at the virtual registry, with the token as `_authToken`.
- Maven: `settings.xml` `<server>` block for the virtual registry with the token as the password.
- PyPI: `pip.conf` / `~/.pip/pip.conf` index-url pointing at the virtual registry, embedding the token.
- Helm: `helm repo add <name> <virtual-registry-url> --username <user> --password <token>` (or
  `helm registry login <virtual-registry-host>` for OCI-based Helm registries).
- Generic: no client config file — authenticate per request with `curl -u <user>:<token>` (or a
  bearer header) against the virtual registry's REST upload/download endpoint.

Never point any client config at an upstream registry's endpoint — only the virtual registry is a valid
client target.

### Phase 7: Smoke test

Push one sample artifact per format through the virtual registry, then pull it back. For a
virtual+upstream topology, also pull one public artifact through the same virtual registry to confirm
the proxy/cache path works. Report pass/fail per format; do not claim onboarding succeeded for a format
whose smoke test failed or was skipped.

### Phase 8: Summarize and hand off

Use [operation-summary.md](../../../templates/operation-summary.md). Point to `manage-artifacts` for
further configuration (security scanning policy, retention/lifecycle, RBAC changes, replication) and to
`migrate-artifacts` if the user's actual goal is moving existing artifacts off another registry vendor
rather than a clean first-time setup.

## Examples

- "Onboard our team onto Artifact Registry for Docker and npm" — Phases 1-8 for two formats.
- "We only publish internally, nothing from Docker Hub" — Phase 3 resolves to virtual-only, no upstream.
- "Can you just create a token for me so this goes faster?" — Phase 4 declines, asks the user to create
  or supply one instead.
- "I don't have npm installed yet" — Phase 2 gives the install command, then continues once confirmed.
- "We're moving off JFrog, can you onboard us?" — clarify intent; if it's actually a migration, hand off
  to `migrate-artifacts` instead of running this skill start to finish.

## Performance Notes

- Phase 5's delegation avoids re-implementing registry creation logic that `manage-artifacts` already
  owns and keeps the two skills from drifting apart as AR's API evolves.
- Skipping Phase 2 for a format produces a client config the customer's tooling can't use yet — always
  confirm the client exists before handing back config for it.
- The topology decision in Phase 3 is cheap to get right up front and expensive to unwind later: a
  client pointed directly at an upstream never gets later-added virtual-registry features (RBAC,
  aggregation, firewall policy) without a config change on their side.

## Troubleshooting

| Problem | Solution |
|---------|----------|
| User wants you to create the token | Decline; ask them to create or supply one. Do not proceed past Phase 4 without it. |
| Push/pull fails against the virtual registry | Re-check the client is pointed at the virtual endpoint, not an upstream or bare registry; confirm the token has the right scopes. |
| Public package pulls fail through a virtual+upstream registry | Check the upstream was actually attached in Phase 5's `manage-artifacts` call, not just the virtual registry. |
| Customer has no package-manager client installed | Give the install command/link in Phase 2; do not fabricate a working client config for a format they can't yet use. |
| Customer says they're migrating off another registry | Stop and hand off to `migrate-artifacts` — this skill is for a clean first-time setup. |
