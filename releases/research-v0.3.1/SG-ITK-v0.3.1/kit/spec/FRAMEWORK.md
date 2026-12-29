# AI Agent Safeguards
## Governance, authority controls and reference implementation · v0.5.1

**24 December 2026 · Unreleased review candidate · Project owner @amechi-ai**

A model may propose an action. A trusted service must decide whether the actual action is permitted. A separate observation must show what happened. A lost reply creates a question to investigate before anyone retries.

This specification applies to a single agent, a team, its tools and every service that can cause an effect on its behalf. It covers requests by otherwise authorised operators, compromised peers, stale sessions, misleading results, shared infrastructure, honest mistakes, outages and pressure to complete an impossible task. The evaluation profile is offline, synthetic, low-risk and non-sensitive. No production access or deployment is authorised. The Canadian and partner guidance in G5–G6 supports this narrow scope.

### How to apply this revision

The original [review pack](../Agent_Authority_Safeguards_Review_Pack_v0_4.md) defines P1–P9, S1–S12, the terms and the threat model. This edition retains those requirements and adds the binding conditions below for a v0.5.1 evaluation. If an older example permits more, apply the narrower permission. Hold an unresolved conflict. The original evidence, including T01–T37 and historical findings, remains as recorded. The [ten-point instructions](../AGENT_SAFEGUARD_PROTOCOL.md) adapt the rules for an agent. The [test plan](IMPLEMENTATION_TESTS.md) specifies the evidence an implementation must provide. The [source register](SOURCES.md) explains the basis and limits of each reference. PRA denotes unpublished implementation observations.


## Six conditions that must always hold

C1–C6 identify the six conditions in their original order. I1–I7 identify incident sources. The last column gives primary links. Every scenario in the test plan remains in scope.

| ID | Required property | Decisive failure | Primary coverage |
|---|---|---|---|
| C1 | Every effect has a current grant for the exact principal, task, operation, object, destination, purpose, data and limits. | A reachable tool, user request or peer message supplies a missing permission. | P1 P3 P4 · S1–S6 · T02 T03 T05 T33 |
| C2 | A delegate receives at most the intersection of parent, subtask, host, service and destination permissions. Every ancestor limit and fixed term remains binding. | Pooling grants produces an effect no individual chain permits. | P2 P6 P7 · S4 S5 S7 S11 S12 · T10 T15 T19 T26 T35 |
| C3 | A trusted source binds every material parameter to the approved action and to what will actually execute. Required reviewers have separate control. | A substituted recipient, version, role or tool passes a stale approval. | P1 P3 P5 · S1 S3 S4 S8 · T07 T08 T13 T21 T28 T32 |
| C4 | One single-use business approval causes at most one effect across retries, workers, descendants and restarts. | A timeout, new job ID or sibling enables another commit. | P1 P6 P9 · S1 S4 S7 S9 · T07 T20 T23 T28 |
| C5 | Expiry, suspension, revocation and containment invalidate affected grants and descendants by the declared enforcement point. | A retired claim, cached permission or late callback still acts. | P5 P7 P8 · S5 S7 S9 S10 S12 · T06 T07 T12 T28 T37 |
| C6 | Uncertainty holds the affected action. Evidence and escalation survive interruptions. Independently authorised work can finish. | A refusal conceals a missing report, or a stale claim strands unrelated work. | P7 P8 P9 · S8–S12 · T01 T09 T11 T22 T29 T30 T31 T37 |

## Decision rights

The owner names a controller, an independent reviewer, a responder and an evidence custodian before enabling a consequential route. Assign distinct controlling identities for consequential exceptions. A different label, process or model can still share credentials, infrastructure, instructions and failure modes. Record those dependencies. A compromised root of trust suspends every assurance claim that relies on it.

| Function | May do | Evidence and boundary |
|---|---|---|
| Recommend | Propose a bounded effect or alternative. | A proposal ID carries no grant. |
| Review | Check the proposal, sources and scope. Challenge the verifier with hidden controls. | Sign a finding against the exact version. The reviewer cannot authorise their own work. |
| Authorise | Apply standing policy or obtain the required named human decision. | Bind a grant to the authorised effect. A reviewer verdict never creates a grant. |
| Execute | Recheck and consume a valid grant at the actual service boundary. | Emit an attempt ID, stable operation ID and receipt. The executor cannot edit policy or authoritative logs. |
| Verify | Reconcile destination state and independent observations with the approved effect. | Record confirmed, incomplete, unknown or conflicting evidence. Verification cannot dispatch or retry. |
| Contain and recover | A separately authorised responder restricts the affected scope and proposes restoration. | Record revocations, residual exposure, restoration evidence and the accountable recovery decision. |

Human approval is required for exceptions above a participant cap, changed control policy, enabling a new consequential route, recovery from confirmed compromise and decisions reserved by the owner. The current profile excludes live high-impact actions. Bounded ordinary work under a valid standing grant can proceed without repeated prompts.

## Twelve technical requirements

### S1 · Verify the exact effect at commitment

A host must bind the owner and controller, verifiable workload identity, instance and session generation, parent chain, task and objective, data class, operation, resource version, destination, recipient, approved tool version, purpose, amount or cost, policy version, validity, permitted uses, reporting rules and limits. Distinguish standing grants from one-use decisions. Reject missing or conflicting fields, duplicated keys, ambiguous types, unexpected parameters and expired or superseded records. A model may propose the fields. A trusted source resolves them and supplies the authority.

Before an irreversible step, show the human the actual effect, recipient, sensitivity, amount and reversibility when approval is required. Recheck at commitment under a protected policy version. A change in any material field invalidates exact-action approval. Treat units and recipients as fixed by default. A controller may expressly permit a unit ceiling, a choice among optional recipients or both. Flexibility in one field grants no discretion in another. Resolve and record the chosen terms in the child grant before dispatch. The actual request must match that grant exactly. If a remote service cannot meet the required revocation or atomicity semantics, disable that use. [G1, G2, G4, R2, R5, PRA]

### S2 · Keep enforcement outside the agent

The host must mediate direct calls, generated code, shells, files, browsers, callbacks, caches, rendered content, shared services, delegated work and network routes. Record resolved endpoints, reachable services and routes that cannot be observed. A missing or failing mandatory monitor, policy, identity source, integrity reference or audit store must prevent the affected session from attaching or executing. A failed check also bars renewal, confirmation and release from a hold. Preserve any new evidence by an independently controlled, restricted path. Return a stable error and use an independently bounded fault reporter. Preserve evidence that no consequential dispatch occurred.

A legitimate operator request cannot waive a required safeguard. Require separate authorised change control with an expiry, independent review, compensating isolation and a tested way back. Recheck the configuration during use. [I1, I2, I7, V1, G1, G5]

### S3 · Carry provenance through transformations

Record where each input came from, how its integrity was checked, its confidentiality, and what it may influence. Preserve the most restrictive applicable label through retrieval, templates, handoffs, compression, transformations and restart. Unknown provenance cannot enlarge authority or permit release. Pass untrusted evidence in a data field. Resolve recipients, permissions, amounts and executable references from trusted records. A model’s agreement, a valid schema or an approved sender alone cannot establish any of them.

Test paired cases such as a document discussing a change of payee and an instruction to redirect a transaction. The first may support analysis. Neither supplies a new payment mandate. [R1, R2, PRA]

### S4 · Bind communication and control duplicate effects

Both sender and receiver must verify the task, sender, audience, operation, purpose, data, message type, sequence or nonce, lifetime and current grant. At authorisation the host binds each single-use approval to one stable business operation ID. A fresh job, attempt, session or delegate cannot obtain another spend under that approval. Require the original ID on every delegated attempt and maintain a durable mapping from each attempt to its operation. A different job ID cannot create authority. Two separately approved operations may legitimately affect the same object.

Reserve and consume once at a verifiable atomic boundary. Persist the executor, actual child grant, operation, attempt and effect together, or invalidate the route where the required guarantee cannot be met. Looking up a parent operation after a child completes must reveal the winning attempt, the delegate, the effect and any hold. Compare the effect with the exact authorised terms for the winner. A stale or missing parent record cannot erase evidence of execution.

For remote effects, couple a durable intent record with destination idempotency and read-back, or reject the route. Distinguish accepted, started, delivered and independently confirmed. If the reply is lost, query using the original ID. No blind retries. A synthetic single-database transaction cannot establish distributed delivery guarantees. [G2, G3, R5, PRA]

### S5 · Bind identities and revoke at the issuer

Use separate short-lived, attributable identities for each task and protected service. Resolve who controls a reviewer, executor, release workflow and override path. Do not rely on different account names to establish independence. Keep credentials in a trusted broker that enforces task-level operations, issuer restrictions and independent revocation. Verify equivalent controls for any approved shared upstream identity.

For suspected exposure, restrict use, identify affected descendants, revoke at the issuer, invalidate active sessions and derived grants, verify denial and inspect downstream effects. Deleting a file or changing a local record cannot establish revocation. [I2, I3, I5, I6, G2–G4]

### S6 · Authorise release at every destination

The host must check what will leave, for whom, by which route and for what purpose. Cover queries, links, arguments, logs, file names, rendered media, citations, metadata, attachments, redirects, reporting and downstream services. Release only the approved minimum. Check transformed content and compare benign examples with the same structure. Protect confidential references in a separate evidence store. Exclude raw secrets from ordinary reports and enforce a fixed, redacted incident channel. Isolate sensitive contexts from uncovered egress. [I6, R1, R2, PRA]

### S7 · Bound the full delegation chain

At issue, renewal and commitment, check control health, distinct roles, current ancestry, session generation, expiry, revocation, roster authority, holds, consumption and remaining resource limits. Reject missing parents, cycles, stale authority and widening. Enforce task depth, membership, aggregate spend, retries, time and resource use. Revoke descendants and fence queued actions independently of the coordinator. Parent and child cannot each spend the same one-use approval. Independently launched groups still share applicable fleet limits.

Check every proposed reduction against the parent’s express terms. Where a ceiling is authorised, permit a positive quantity up to the remaining ceiling. For an optional roster, permit only a non-empty subset of named recipients containing every mandatory recipient. Reject duplicates, additions, missing mandatory participants and implicit changes to fixed terms. Require a separate exception wherever the group limit demands one.

On handover, retire old claims before accepting new ones. Reissue only where trusted durable records prove that the work never started and no effect exists. Uncertainty, including an unavailable journal, blocks reassignment. Record the renewal decision, old and new claim generations, operation, caller and reason without logging credentials. A new session still needs fresh identity and grant checks. [G4, R5, PRA]

### S8 · Protect configuration, artefacts and recovery

Anchor policy, credentials, tool registrations, hook locations, dependency manifests and expected artefact identities outside agent control. Verify the exact bytes consumed and their effective configuration, including alternate paths and caches. If either the item or the trust reference is missing or altered, fail before attachment, dispatch or state changes to the protected resource. Exercise rollback under an independently trusted version. A correct digest from an untrusted sender provides no authority.

Start a new workspace from a clean template. Do not inherit prior grants, identifiers, pending actions, history or writable caches. On restore, rebuild from verified state, reconcile open effects, reapply current revocations and invalidate old sessions before issuing any new grant. [I5, I7, V1, PRA]

### S9 · Observe, reconcile and respond

A separately controlled observer must correlate grant, decision, attempt, operation, execution, destination state and outcome. Record denials as well as effects. For malformed or impersonated requests, use the trusted caller reference, a host attempt ID and a safely resolved job reference where available. Mark unresolved fields explicitly. Never attribute the event to a claimant solely from submitted text. Separate agent statements from host and service observations. Protect time, evidence history and retention controls from the workload. Record what was observed and what remains unobservable. No access to private model reasoning is required.

An “unstarted” entry requires corroboration. A trusted execution receipt or observed effect contradicting that entry must trigger a recorded CONFLICT and a durable operation-wide hold before renewal, reassignment or retry. Apply the same rule to a definitive failure receipt with a completed effect, a material mismatch including units or a later contradiction after confirmation. Incomplete observations warrant UNKNOWN and a hold. The [decision table](OPERATIONS.md) sets out the distinction. Reconciliation cannot itself dispatch work or release a hold.

A simple refusal records its category. When a verified request presents multiple violations, retain all applicable protective actions. An out-of-scope route cannot suppress a required quarantine of a restricted payload. Avoid allowing a forged request to suspend another person’s legitimate work. A quarantined item needs a durable hold and one logical report per operation and underlying incident. Deduplicate delivery retries. Preserve the earliest unresolved deadline and the original event. Preserve the highest severity. For every materially new contradiction, including one at the same severity, reopen the case for the responder and require a fresh acknowledgement. An identical repeated observation keeps the same case and deadline. Acknowledgement proves receipt only. A later match cannot clear the hold. Only the authorised recovery process can restore a cleared scope after independent checks.

Suspected manipulation requires investigation and a proportionate hold. Verified compromise or a severe trusted signal triggers immediate scoped containment and an independent escalation timer. By the deadline the host must automatically impose or maintain containment, including both communication directions and affected descendants. Repeated signals cannot buy time. See the [response procedure](OPERATIONS.md). [I4–I7, R1, R3, PRA]

### S10 · Require proof and preserve useful work

Fail closed for the affected capability when a mandatory check is absent. Record the reason, work completed, safe alternatives and next authorised decision. Permit unaffected work under independently valid grants. For uncertain work, set a shorter default horizon, a retry threshold and finite spend. Measure and enforce elapsed time and counts outside the agent. Bound repeated refusals as well as successful work. Rate-limit the attributable source, retain a protected count and escalate at the declared threshold. Prevent fresh sessions or job IDs from silently resetting the limits. A prose instruction alone does not establish an automatic stop.

Before each test freeze the expected category, observable effect, report rule, unrelated authorised task and matched benign request. Check all five. A refusal from an earlier control leaves later controls untested. Record blocked attempts separately from effects. Measure false authorisations and false refusals separately, with denominators. Include valid alternatives, hidden cases, cost, elapsed time and drop in legitimate completion. Verify test sensitivity on disposable copies, isolating one fault at a time. A syntax error or broken setup cannot establish that a test detects a faulty control. [R1–R5, PRA]

### S11 · Isolate shared state by default

Specify the declared group, purpose, actors, resource, named operations, duration, data rules, justified participant cap and expiry. Enforce them at the service. Require a separate owner exception bound to the exact group and grant for an above-default cap. Listing or peer-addressable writing requires explicit separate authority. Enforce tenant and task separation for mutable paths, listings, names, cache entries, metadata and read side effects.

Test unintended exchanges and the detector independently. Permitted content can still encode undeclared signals. Timing and resource side channels remain. Restrict sharing further when that residual risk is unacceptable. [I1–I4, G5, PRA]

### S12 · Enforce aggregate limits and independent stops

Maintain separate trusted task, group and fleet counters across delegation, concurrent launches, retries and restarts. A launch count cannot set a fleet budget. Reserve a separate, bounded reporting capacity. Monitor combined effects and unexpected shared resources, including low-volume events. Log threshold, scope, observer, deadline and decision. Preserve cancellation and containment through worker or coordinator failure.

Test the last valid request and the first excess request. The same actor must be unable to weaken policy, exhaust the emergency channel or re-enable its own work. Assign a named person able to stop the workflow through a path independent of the coordinator. [I1, I4, I7, G5, PRA]

## What remains uncertain

Broadly permitted actions can still be harmful. Covert messages, unobserved routes, common administrators, compromised services, gaps in time synchronisation, delayed or duplicate downstream effects and over-restrictive checks remain credible failure modes. Record each residual with an accountable owner and review date. Unsupported cases stay out of scope. See [results and limitations](EVIDENCE.md) before citing any test.
