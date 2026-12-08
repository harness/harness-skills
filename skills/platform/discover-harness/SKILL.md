---
name: discover-harness
description: >-
  Build a current, source-backed understanding of Harness before helping with
  Harness work, prioritizing Continuous Integration (CI), Continuous Delivery
  and GitOps (CD), and Security Testing Orchestration (STO). Read Harness's
  llms.txt indexes, developer documentation, API reference, and Terraform
  provider documentation. Use when Harness Skills is newly installed, before
  the first Harness recommendation or implementation in a session, or when
  asked to learn, discover, explain, or research Harness and its current
  capabilities. Do not use for live account or feature-flag inventory,
  pipeline creation, scanner configuration, or other implementation tasks;
  complete discovery, then use the task-specific skill.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: Learn current Harness CI, CD, STO, API, and Terraform docs after installation
license: Apache-2.0
compatibility: >-
  Requires web access to official Harness and Terraform Registry sources. No
  Harness account, API key, or Harness MCP server is required for discovery.
---

# Discover Harness

Establish a current Harness mental model from official sources before making
recommendations. This is a read-only documentation workflow: it does not call
Harness APIs, inspect a Harness account, run Terraform, or change local files.

## Instructions

### Phase 1: Establish the discovery scope

Run this workflow after Harness Skills is installed and before the first
Harness recommendation or implementation in the session. If discovery already
ran in this session, reuse its summary and fetch only the additional pages
needed for the new task.

Default to a broad first-run overview of **CI, CD, and STO**. If the user has a
specific question, retain that priority order but spend most of the effort on
the relevant product and integration docs. Do not delay discovery to ask for
account, organization, or project details; public documentation does not need
them.

### Phase 2: Read the Harness llms.txt indexes

Fetch both indexes directly rather than relying on model memory or generic web
search:

1. [Harness product llms.txt](https://www.harness.io/llms.txt) — learn the
   current platform positioning and product map. Extract the CI, CD, and STO
   entries first. Use this source for positioning, not technical syntax.
2. [Harness developer documentation llms.txt](https://developer.harness.io/llms.txt)
   — use the index to locate current documentation. Start with **Builds** for
   CI, **Deployments** for CD, **Security Testing Orchestration**, **Harness
   Platform**, and **API Reference**.

The indexes are navigation aids, not proof that a linked page was read. Fetch
the actual pages needed for the summary. Prefer the Markdown URLs listed by
the index; when visiting a normal developer documentation URL, append `.md`
for its agent-friendly version.

### Phase 3: Prioritize CI, CD, and STO documentation

On a first run, read these overview pages and identify each module's purpose,
core concepts, and relationship to the other two modules:

| Priority | Required overview | Follow-up documentation |
|----------|-------------------|-------------------------|
| Harness CI | [Harness Continuous Integration overview](https://developer.harness.io/continuous-integration/new-to-harness-ci/overview.md) | Key concepts, supported platforms, build infrastructure, caching, tests, and pipeline creation as relevant |
| Harness CD | [Continuous Delivery overview](https://developer.harness.io/continuous-delivery/new-to-continuous-delivery/overview.md) | Services, environments, infrastructure, deployment strategies, GitOps, approvals, and rollback as relevant |
| Harness STO | [Security Testing Orchestration overview](https://developer.harness.io/security-testing-orchestration/new-to-sto/overview.md) | Scan modes, supported scanners, targets and baselines, severity gates, exemptions, and remediation as relevant |

Also read the [Harness Platform overview](https://developer.harness.io/harness-platform/new-to-harness-platform/overview.md)
for shared concepts such as accounts, organizations, projects, connectors,
delegates, pipelines, and RBAC. Use the llms.txt index to find task-specific
pages rather than guessing legacy `/docs/` paths.

### Phase 4: Read the API and Terraform integration docs

Consult both integration surfaces during first-run discovery, then go deeper
only when the user's task needs them.

**Harness API**

1. Read the [Harness API introduction](https://apidocs.harness.io/index.html.md)
   for authentication, common parameters, status codes, versioning, and
   pagination.
2. For an API question, follow the relevant resource and operation's Markdown
   link. Read the exact method, path, scope, request fields, and response
   fields before proposing an API call.
3. Documentation discovery is not API execution. Never send credentials to a
   documentation endpoint or turn a read-only discovery run into a REST write.

**Harness Terraform provider**

1. Read the [latest Harness provider documentation](https://registry.terraform.io/providers/harness/harness/latest)
   and identify the current provider version, authentication model, and
   relevant resource or data source documentation.
2. For Terraform work, read the specific resource or data source page before
   writing HCL. Do not assume a Harness API endpoint has equivalent Terraform
   coverage, or that a Terraform attribute maps directly to an API field.
3. If the Registry UI requires JavaScript, use the machine-readable
   [provider metadata](https://registry.terraform.io/v1/providers/harness/harness)
   to resolve the latest `version`, release `tag`, and available docs. Read the
   corresponding tagged documentation from the linked official source
   repository rather than using an unversioned `main` branch as proof of the
   latest release.

Do not hard-code a provider version in the resulting guidance unless the user
asks to pin one. Record which version was consulted when version-specific
behavior matters.

### Phase 5: Synthesize and hand off

Return a concise discovery brief containing:

- **Harness mental model:** the platform's role and shared resource hierarchy.
- **CI, CD, and STO:** one short section per priority module, including how
  build/test, deployment, and security scanning can work together in pipelines.
- **Integration paths:** when to use the REST API versus the Terraform
  provider, with any task-relevant endpoint or resource names verified in the
  docs.
- **Source coverage:** direct links to pages actually read, the Terraform
  provider version when known, and any source that could not be reached.
- **Recommended next step:** the most relevant installed Harness skill for the
  user's task. Do not perform that implementation in this skill.

Distinguish documented facts from inferences. Do not claim that a feature is
enabled in the user's account, that every documented API is available through
Harness MCP, or that the agent will remember the brief across future sessions.

For a subsequent implementation request, load the task-specific skill and use
its schema discovery, validation, approval, and verification workflow. Treat
this discovery brief as current documentation context, not a substitute for
those checks.

## Examples

- "I just installed Harness Skills. Learn Harness before helping me." — Run
  the complete read-only first-run workflow and return the discovery brief.
- "What is Harness, and how do CI, CD, and STO fit together?" — Read both
  indexes and all three priority overviews, then explain the relationship with
  citations.
- "Find the API for launching a pipeline." — Use the API introduction and the
  exact pipeline execution operation documentation; do not execute it.
- "Create Harness pipelines with Terraform." — Read the latest provider docs
  and the specific pipeline resource page, then hand off implementation to the
  appropriate workflow.
- "Show me the stale feature flags in my project." — Do not run product
  discovery; use `discover-feature-flags` for live FME inventory instead.

## Performance Notes

- Fetch the two llms.txt indexes once per session. Do not crawl every linked
  page or download and parse the entire OpenAPI bundle for a simple question.
- Read the three priority overviews plus the platform, API, and provider entry
  pages on first run. Fetch independent pages in parallel when supported.
- Use llms.txt and `.md` pages to reduce HTML noise. Prefer a few exact,
  task-relevant pages over broad web-search snippets.
- Keep the brief in the current conversation. Re-read version-sensitive API or
  Terraform pages for a later task instead of assuming they are unchanged.

## Troubleshooting

| Problem | Recovery |
|---------|----------|
| A Harness llms.txt index is unavailable | Try the other index and its direct overview links; report the unavailable source instead of claiming complete coverage |
| A documentation page is truncated or too large | Use its section links or linked Markdown operation pages; do not infer unread sections |
| Terraform Registry only returns a JavaScript shell | Use the provider metadata endpoint and its official tagged source documentation |
| Marketing and technical docs differ | Use technical docs for behavior and configuration, and mention the discrepancy if it affects the answer |
| Web access is blocked | State which required sources were not read; do not substitute model memory and call discovery complete |
| The user needs live resource state or implementation | Stop discovery and hand off to the relevant Harness skill with the source-backed context |
