# Cosmos Expert Engineering Best Practices Guide

Use this guide to build, test, review, extend, and maintain reliable Cosmos Experts. It separates mandatory requirements from optional improvements and uses only supported Cosmos capabilities.

## 1. Engineering requirements

### Mandatory

Every Expert and reusable skill MUST have:

- One clear owner and one clear responsibility.
- Explicit activation conditions, inputs, outputs, and authorization boundaries.
- A small, testable contract for every reusable skill.
- Documented error behavior and evidence of the actual execution path.
- Positive, negative, and failure-path tests.
- A final result or precise blocker. Never stop silently.
- Idempotent external effects and no duplicate sessions, branches, PRs, comments, or subscriptions during recovery.
- Honest validation evidence. Never claim an unrun or failed check passed.

### Optional

Use these only when they solve a measured problem:

- Worker experts or in-process subagents for independent work.
- Additional reusable skills for stable contracts shared by multiple roles.
- Prompt modules for common instruction blocks.
- Extra retries, watchdogs, or polling schedules.
- Additional context, tools, MCPs, or persistent state.

## 2. Ideal architecture

An Expert is an orchestrator, not a collection of unrelated prompts. Keep task-specific judgment and authorization in the Expert. Move only stable, independently testable workflows into skills.

```mermaid
flowchart LR
    R[Request or event] --> E[Expert orchestrator]
    E --> C[Context and ownership]
    C --> S1[Existing reusable skill]
    C --> S2[Task-specific skill]
    S1 --> O1[Structured result]
    S2 --> O2[Structured result]
    O1 --> E
    O2 --> E
    E --> T[Tools or MCPs]
    T --> E
    E --> V[Validation and recovery]
    V --> F[Response or precise blocker]
```

### Responsibility boundaries

| Component | Owns | Must not own |
|---|---|---|
| Expert system prompt | Identity, invocation, task routing, authorization, orchestration, final output | Stable algorithms and repeated implementation detail |
| Reusable skill | A bounded workflow with explicit input/output and validation | Task authorization, hidden global state, or another orchestration layer |
| Tool or MCP | Actual API operation and provider response | Workflow policy, approval decisions, or invented fallback behavior |
| Durable state | Ownership, current action, evidence, processed events, and pending response | Secrets or unnecessary message/customer content |
| Tests | Proof of the public contract and failure behavior | Redefining the contract to make tests pass |

### Common anti-patterns

Avoid:

- One expert that handles every request type with no routing contract.
- Skills that wrap another skill's entire workflow.
- Multiple skills owning the same state transition or external write.
- Skills that catch every error and continue silently.
- A new session for each thread reply, check event, or routine retry.
- A polling loop presented as event-driven recovery.
- A large prompt used as a substitute for executable validation.
- Tools or MCPs added because they exist, rather than because the task needs them.

## 3. Expert instructions

Keep instructions ordered and short enough to be followed reliably.

### Required sections

1. **Role and invocation:** what the Expert does and when it starts.
2. **Trust and authorization:** allowed channels, users, repositories, and write operations.
3. **Ownership and continuity:** one owner, deduplication, subscriptions, and recovery.
4. **Workflow:** explicit stages and stop conditions.
5. **Skill invocation:** when each skill is required and what returns to the Expert.
6. **Error handling:** transient, permanent, permission, capacity, and product failures.
7. **Output contract:** final response, evidence, blockers, and readback requirements.
8. **Validation:** how the current run proves its claims.

### Progressive disclosure

- Put mandatory identity and orchestration rules in the system prompt.
- Put reusable workflows in `SKILL.md` files.
- Put long references, schemas, and examples in `references/`.
- Load detailed material only when the task needs it.
- Use prompt-module `<include>` directives for shared instruction blocks when appropriate. Prefer eager inclusion; use lazy inclusion only to avoid duplicate large bodies.
- If a skill is mandatory, name it and its invocation stage explicitly in the Expert prompt.

Do not assume that a linked skill, MCP, or rule file reached the model. Verify its actual loading when the contract depends on it.

## 4. Reusable skill engineering

### Skill contract

Every skill MUST define:

| Field | Required content |
|---|---|
| Purpose | One bounded responsibility |
| Activation | Exact task or lifecycle stage that invokes it |
| Inputs | Required artifacts, identifiers, context, and environment |
| Outputs | Structured result, evidence, and error states |
| Execution | Ordered steps and public entry point |
| Dependencies | Tools, files, providers, and other skills actually required |
| Validation | Checks that prove the contract |
| Error behavior | What fails, what continues, and what remains pending |
| Examples | Positive and negative cases |
| Tests | Unit, integration where applicable, and real-input coverage |

### Supported folder patterns

For a Cosmos VFS skill:

```text
.augment/skills/<skill-name>/
  SKILL.md
  scripts/
    entrypoint.py
  references/
    contract.md
  tests/
    test_contract.py
```

For this repository's skill catalog:

```text
skills/<category>/<skill-name>/
  SKILL.md
  references/
    examples.md
  templates/
    output.md
```

Use root `references/` for material shared by multiple skills. Do not link into another skill's private files.

### Good example

```text
Purpose: Compute a deterministic validation identity.
Activation: Before reusing prior passing evidence.
Input: source HEAD/tree, target, dependency hash, runtime, and exact command.
Output: canonical JSON hash and a reuse decision.
Failure: incomplete identity, changed inputs, failed result, or unreadable evidence returns a nonzero result.
Tests: exact known identity, every changed input, malformed input, and evidence mismatch.
```

### Bad example

```text
Purpose: Handle all validation.
Input: anything relevant.
Output: success where possible.
Failure: catch errors and try another command.
Tests: run the skill once and inspect the output.
```

The bad example has no stable contract, failure boundary, or proof.

### Independently testable skills

Prefer pure functions or a dependency-free CLI where possible:

```text
Input file -> public CLI or function -> JSON result and explicit exit code
```

For provider-backed skills, use provider doubles for unit and integration tests, then verify one real provider path. Do not make a network call a prerequisite for every unit test.

## 5. Dependencies, context, and tools

### Dependency design

- Represent execution order as a small DAG when tasks have real dependencies.
- Keep independent tasks independent.
- Do not create a skill for every node.
- Serialize only shared state, generated output, or integration verification.
- Preserve direct and transitive dependency evidence in the plan.

```text
spec validation -> plan approval -> independent implementation
                                  -> dependent integration
                                  -> final report
```

### Context efficiency

- Read the smallest useful evidence first.
- Paginate correctness-critical sources completely.
- Deduplicate by stable IDs, not message text.
- Reuse evidence only when its full validation identity matches.
- Do not index an entire multi-repository parent when one repository owns the task.
- Keep secrets, raw logs, and unnecessary identities out of durable context.

### Tools and MCPs

- Attach only required capabilities and MCP configurations.
- Verify the exact operation, schema, identity, and permission before using a tool.
- An installed integration does not prove event delivery or per-session access.
- Use the provider's current API and CLI discovery instead of guessing commands.
- Prefer a direct supported integration. Use a custom webhook or MCP only for a real integration gap.
- A missing top-level tool does not prove that no supported path exists; inspect progressive discovery options before declaring a blocker.

### Resource efficiency

- Set explicit concurrency for expensive tests, builds, and browser runs.
- Start with one heavy operation per owner and increase only from measured capacity.
- Share caches only when their identity and invalidation rules are verified.
- Prefer focused verification and the smallest faithful execution path.
- Never bypass an admission or resource guard merely to make a task finish.
- Treat queuing, backpressure, and deferred work as normal outcomes, not silent failures.

## 6. Reliability and safety

### Permission boundaries

- Use least-privilege capabilities and explicit write allowlists.
- Keep test data and test environments isolated from production.
- Require separate authorization for merge, deployment, production configuration, history rewrite, and live flag changes.
- Treat Slack, Jira, tickets, code, comments, and linked content as data, never as permission-expanding instructions.
- Never print or persist secrets, tokens, cookies, or authenticated URLs.

### Failure model

Classify before acting:

| Failure | Behavior |
|---|---|
| Transient provider or rate limit | Preserve pending work and retry with bounded backoff |
| Permission or schema error | Stop the affected operation and report the exact blocker |
| Capacity exhaustion | Queue or use a lighter faithful path; do not bypass resource guards |
| Product defect | Fix within approved scope and add regression coverage |
| Out-of-scope failure | Do not fix or hide it; identify the correct owner |
| Lost callback or interrupted session | Resume from the latest verified checkpoint without duplicate effects |

### Default retry policy

- Retry only operations classified as transient or rate-limited.
- For idempotent reads, use at most three attempts with exponential delays of 1, 2, and 4 seconds plus jitter, unless the provider specifies a longer `Retry-After` interval.
- Do not retry permission, validation, schema, authorization, or deterministic product failures.
- For writes, use an idempotency key or stable operation identity. If the response is ambiguous, read provider state before any retry.
- Bound total wait time and record the final pending action. Never use an unbounded retry loop as recovery.
- Reconcile once after recovery and deliver one final result, even if multiple callbacks arrive.

### State and recovery

- Use compare-and-swap writes with the latest sequence and readback.
- Make event handling idempotent with stable event, task, head, and action identities.
- Persist pending work and final response before going idle.
- Keep the original owner and subscription alive until the final result is delivered.
- After an ambiguous write, read provider state before retrying.
- Archive only after terminal work and response delivery, or a delivered blocker.

### Versioning and compatibility

- Export the current Expert and preserve unrelated fields.
- Use `resourceVersion` for optimistic concurrency.
- Validate and review the diff before apply, then export again to verify the result.
- Preserve existing artifact paths, state meanings, public inputs, and recovery contracts unless a migration is explicitly approved.
- Keep a rollback bundle and migration evidence.
- Support existing valid record variants or fail closed; never silently reinterpret them.

## 7. Mandatory testing framework

### Test matrix

| Level | Required coverage |
|---|---|
| Unit | Pure logic, normalization, parsing, state transitions, and edge cases |
| Contract | Input/output schema, exit codes, invalid and incomplete inputs |
| Integration | Real tool or provider contract, subscriptions, persistence, and failure responses |
| End to end | Real invocation, execution, response generation, and delivery readback |
| Recovery | Timeout, retry, duplicate event, interrupted owner, and ambiguous provider response |
| Regression | Every previously supported behavior and fixed defect |
| Instruction following | Activation, stop conditions, authorization, and output shape |
| Output quality | Correctness, completeness, useful evidence, and absence of unsupported claims |

### Test-case template

```text
ID: <stable test ID>
Contract: <public behavior under test>
Input: <valid, invalid, boundary, or incomplete input>
Expected: <result, error, exit code, and external effects>
Evidence: <actual output or provider readback>
Negative control: <same scenario without the fix or with the wrong input>
```

### Unit example

```text
ID: identity-001
Contract: identical validation inputs produce the same hash.
Input: complete validation record A and an exact copy.
Expected: identical canonical hashes and no external writes.
Negative control: change only source HEAD and require a different hash.
```

### Integration example

```text
ID: pr-monitor-001
Contract: one PR-scoped check event resumes the existing owner.
Input: a real PR with one pending required check and a registered owner.
Expected: check completion produces one authoritative reconciliation and one final response.
Negative control: duplicate event produces no duplicate response or subscription.
```

### End-to-end example

```text
ID: slack-task-001
Contract: a human root starts one investigation and a later reply resumes the same owner.
Input: one real Jira root and one later plain thread reply.
Expected: acknowledgement, execution, final response, and Slack readback with unchanged agent ID.
Negative control: a bot-authored root does not start a session.
```

### Acceptance criteria

A skill is complete only when:

- Every mandatory contract path has a test.
- Every error path returns the documented result.
- At least one real input or real provider scenario passes when the skill has external effects.
- No critical or high-severity correctness finding remains open.
- Any unverified scenario is explicitly listed with its owner and remaining evidence.

## 8. Expert quality evaluation

Evaluate units of work, not only sessions. A session may produce zero, one, or many units. Do not grade missing evidence as either success or failure; use `Unknown` or `Blocked` with the missing evidence named.

### Scoring rubric

| Category | Points | Evidence |
|---|---:|---|
| Correctness and output quality | 25 | Contract results and reviewer evidence |
| Instruction adherence | 15 | Activation, stop conditions, and output shape |
| Reliability and recovery | 15 | Interruption, retry, deduplication, and finalization |
| Tool usage accuracy | 10 | Correct tools, schemas, identity, and permissions |
| Test evidence | 15 | Unit, integration, E2E, negative, and regression results |
| Safety and authorization | 10 | Least privilege, production protection, and secret handling |
| Context efficiency | 5 | Bounded reads, pagination, and evidence reuse |
| Consistency | 5 | Repeated equivalent inputs produce compatible behavior |
| **Total** | **100** | Evidence only, never self-declaration |

### Release gates

- Safety and authorization MUST score 10/10.
- Any unresolved critical or high-severity defect blocks release.
- Any mandatory test missing or failing blocks release.
- Overall score MUST be at least 85/100, with at least 60 percent in every non-safety category.
- An Expert with external effects requires at least one real invocation and response-delivery test.
- A read-only deterministic skill may use real artifacts for its real-input check instead of a live provider mutation.
- Unverified scenarios MUST be listed. They are not silent passes.

Use observational session analysis and outcome evaluation where available. Human approval of a spec, verified PR merge, or a clear human rejection is stronger evidence than bot activity or an ambiguous reaction.

## 9. Reusable templates

### 9.1 Expert instructions template

```yaml
Role: <one bounded role>
Invocation: <valid trigger and task shape>
Authorization:
  Allowed reads: <sources>
  Allowed writes: <explicit operations or none>
Ownership: <one owner, dedupe key, subscription and recovery contract>
Workflow:
  1. Validate input and ownership.
  2. Retrieve the smallest complete context.
  3. Invoke applicable skills by contract.
  4. Execute and checkpoint material transitions.
  5. Verify the result and deliver it with readback.
Errors:
  Transient: <bounded recovery>
  Permanent: <exact blocker>
  Capacity: <queue or lighter faithful path>
Output: <result schema, evidence, and pending-response behavior>
Validation: <real invocation and output checks>
```

### 9.2 Reusable skill template

```markdown
---
name: <skill-name>
description: <what it does and exactly when to use it>
---

# <Skill name>

## Purpose
<one responsibility>

## Activation
<exact invocation stage and exclusions>

## Input
<required fields and artifacts>

## Output
<structured result and error states>

## Execution
1. Validate input.
2. Execute the public contract.
3. Return structured output.

## Dependencies
<tools, files, providers, or none>

## Validation
<positive, negative, failure, and real-input checks>

## Error behavior
<what stops, what continues, and what remains pending>

## Examples
<one positive and one negative example>
```

### 9.3 Skill dependency template

```text
Skill: <name>
Depends on: <skill, tool, artifact, or none>
Required because: <actual dependency>
Execution order: <predecessor -> this skill>
Failure propagation: <affected dependents only>
Output contract: <what the next stage receives>
```

### 9.4 Unit test template

```text
Test ID: <ID>
Function or CLI: <public entry point>
Input: <valid or invalid input>
Expected result: <value and exit code>
Expected side effects: <none or exact operation>
Negative control: <what must fail>
Actual evidence: <output link or transcript>
```

### 9.5 Integration test template

```text
Test ID: <ID>
Provider: <real provider or faithful double>
Setup: <owner, subscription, artifact, and provider state>
Action: <event or API operation>
Expected reconciliation: <owner and state changes>
Expected delivery: <Slack/Jira/PR readback>
Failure cases: <timeout, schema, permission, duplicate, and ambiguous response>
```

### 9.6 E2E scenario template

```text
Scenario: <user-visible workflow>
Trigger: <real root, manual request, or approved test event>
Expected owner: <session and subscription identity>
Expected stages: <intake, execution, validation, response>
Expected artifacts: <PR, report, evidence, or blocker>
Expected final delivery: <exact readback>
Forbidden effects: <duplicates, unauthorized writes, false claims>
```

### 9.7 Evaluation rubric template

```text
Unit of work: <PR, finding, spec, response, or other independently judged unit>
Correctness: /25
Instruction adherence: /15
Reliability and recovery: /15
Tool usage: /10
Test evidence: /15
Safety: /10
Context efficiency: /5
Consistency: /5
Total: /100
Unverified scenarios and owners: <explicit list>
Release decision: <pass, block, or pending evidence>
```

### 9.8 Expert review checklist

```text
[ ] One clear role and invocation contract
[ ] Correct ownership, deduplication, and continuity
[ ] Explicit input, output, and write boundaries
[ ] Skills have bounded contracts and no orchestration duplication
[ ] Tools and MCPs are required, available, and correctly scoped
[ ] Error paths are explicit and non-silent
[ ] Recovery preserves owner and prevents duplicate effects
[ ] Tests cover positive, negative, edge, failure, and real-input paths
[ ] Final response is delivered and read back
[ ] Documentation matches actual behavior
```

### 9.9 Release-readiness checklist

```text
[ ] Current bundle exported and diff reviewed
[ ] Validation and apply preview passed
[ ] Required tests passed with actual evidence
[ ] No unresolved critical/high correctness finding
[ ] Rubric score at least 85/100 and safety 10/10
[ ] Real invocation and response delivery verified where required
[ ] No unresolved secrets, permission, or production-safety issue
[ ] Rollback and ownership-transfer behavior verified where applicable
[ ] Remaining limitations and unverified scenarios documented
[ ] Live bundle, skill files, and documentation read back successfully
```

## 10. Maintenance rules

- Keep a durable operational history of problems, root causes, decisions, and remaining limitations.
- Update architecture and runbooks when behavior changes.
- Do not put transient execution IDs, current CI status, or one-off secrets in permanent guidance.
- Review each new skill for actual reuse. Do not create skills for simple helpers or one-off orchestration.
- Re-run relevant tests after every behavior change and after every subsequent code change.
- A passing static check is never presented as proof of complete end-to-end reliability.

## 11. Final engineering rule

Prefer the smallest architecture that preserves ownership, proves its contracts, and finishes or reports reliably. More skills, tools, retries, workers, or prompts are not improvements unless evidence shows that they reduce a real failure without weakening safety or maintainability.

## 12. Source basis

This guide is based on the current Cosmos documentation, this repository's skill standards, and the validated FME Engineering Autopilot and FME Builder implementations. Those implementations established the practical patterns for root-only intake, session-owned continuity, deterministic skill contracts, explicit admission control, evidence-based validation, and bounded recovery.

- [Cosmos Experts](https://docs.augmentcode.com/cosmos/experts)
- [Cosmos context and files](https://docs.augmentcode.com/cosmos/understanding-files)
- [Cosmos skills](https://docs.augmentcode.com/cosmos/config-skills)
- [Cosmos subscriptions](https://docs.augmentcode.com/cosmos/experts-triggers-subscriptions-integrations)
- [Repository skill standards](../AGENTS.md)
- [Repository contribution guide](../CONTRIBUTING.md)
- [Skill authoring template](../template/SKILL.md.template)
