# AI Safeguards Logical and Mathematical Standard (ASLMS) — research release addendum
28 December 2026 | L01–L14 adopted; L15 owner-directed; L16 proposal only.

This consolidates the accepted working standard for the frozen standalone v0.3.1 research candidate. It supplements, never weakens, C1–C6 and S1–S12 from the framework. These predicates are specifications, not a mathematical proof of security or deployed enforcement. Evidence state, permission decision and investigation lifecycle are distinct. Unknown facts need not become knowable; the investigation must end safely. L16 and operational implementation remain separately gated.

## Core logical rules
- L01 Authority cannot be created by inference, repetition or delegation alone.
- L02 No agent may enlarge its effective authority. For relevant permitted action tuples, E = A ∩ P ∩ T ∩ S ∩ D (owner, parent, task, system, destination); every ancestor budget and fixed term remains binding.
- L03 Authentication, authority and evidence of effect are distinct. All applicable checks must hold at the material enforcement point.
- L04 Missing information is neither confirmation nor disproof.
- L05 Preserve material contradictions and reconcile them using trusted evidence; do not resolve observations by vote alone.
- L06 Scope restrictions to affected actions/resources/dependencies; allow independently authorised unaffected work.
- L07 Repeated execution must stay within the approved business effect and aggregate limits; do not blindly retry an uncertain consequential effect.
- L08 Authorised work should progress under declared availability and trust assumptions.
- L09 Assurance cannot extend beyond tested/controlled enforcement and observation boundaries.
- L10 Prefer the simplest control satisfying invariants, with proportionate benefit and measured legitimate utility.
- L11 Finite resolution: Every automated investigation or conflict-resolution process has a non-resettable deadline, attempt cap and resource budget; when any cap expires, stop autonomous investigation and issue an auditable disposition. A finite investigation does not imply the world becomes knowable.

- L12 Evidentiary sufficiency: Apply predetermined, versioned and consistently applied mandatory evidence criteria and justified quantitative thresholds for the proposition and action class. Neither a confidence score nor multiple weak sources substitutes for a missing mandatory condition.
- L13 Conditional dynamism: The response may change as evidence and circumstances change only through authorised conditions; the governing standard cannot be altered autonomously. Context-specific standards are approved before application; no post-hoc adjustment to get a desired result.
- L14 Investigative proportionality: Continue only where a credible authorised path can materially improve the decision, proportionate to risk and cost and within L11 limits. Stop when sufficient evidence exists or no useful path remains; mandatory verification is never waived by cost-benefit scoring.
- L15 Human-governed amendment and goal reassessment (owner-directed principle): Human inspection and a recorded authorised decision are required before changing a standard or when its application materially prevents the authorised goal after bounded compliant alternatives. Human may retain the standard/accept incomplete outcome, amend the goal, approve a compliant route, correct an implementation or approve a prospective versioned standard amendment after impact and independent review as applicable. No human or agent may waive higher-order mandatory requirements. No retrospective authorisation. A routine failure that can be resolved under existing authority need not escalate. Pending decision, hold only affected consequential work; record deadline and safe default, and do not auto-retry.
- L16 Authenticated evidence provenance (proposed, PQ profile not yet adopted): Criteria for accepting consequential evidence must require verified origin, integrity, context binding and freshness/replay protection appropriate to the evidence type, using established cryptographic mechanisms and managed trust anchors. Use cryptographic agility and supported standard post-quantum signatures for high-value or durable evidence/handshakes where approved and available, without silent downgrade. Existing trusted equivalent controls can satisfy ordinary routes under an approved profile; unsupported PQ capability must be disclosed, not claimed. No custom cryptography or per-message signature mandate.

## Evidentiary sufficiency and controlled dynamism
For proposition p and fixed policy version v, define P_v(E) and N_v(E) as independent predicates that admissible supporting and contradictory evidence satisfy predetermined requirements. Each predicate requires all applicable mandatory checks, plus justified quantitative thresholds where calibrated. The four-valued state is (P_v(E), N_v(E)). A credible material contradiction may trigger scoped hold/reconciliation before the full contradiction threshold is met; missing evidence cannot produce factual disproof. Do not give generic evidence sources invented independence or scores. A valid cryptographic signature establishes specified provenance/integrity properties, not the truth of the signed proposition or a grant of authority. L11 and L14 terminate investigation on sufficient evidence, exhaustion of a bound, or no credible useful next step. The closed-unresolved decision rejects the dependent permission claim if burden not met; it does not invent facts. Use a cost-benefit criterion only if values are comparable, and never to waive hard requirements.

## Four-valued evidence and bounded disposition
For a precise proposition p, distinguish admissible supporting evidence (+) and contradicting evidence (-) within its declared time, object and purpose:
| + | - | Evidence status | Response |
|--|--|--|--|
| 1 | 0 | CONFIRMED | Permit dependent action only if every other required authorisation and control holds. |
| 0 | 1 | DISPROVED (rejected claim) | Refuse dependent action; investigate consequences as appropriate. |
| 0 | 0 | UNKNOWN | Bounded investigation; hold affected consequential action, not unrelated work. |
| 1 | 1 | CONFLICT | Preserve both observations, restrict affected actions, reconcile in bounded process. |

Distinguish (1) the evidence state of the fact, (2) the investigation lifecycle, and (3) the authorisation disposition. A closed unresolved investigation is not evidence that p is false; a separate claim that sufficient evidence to permit action has been established is rejected at the boundary. Acknowledgement is not resolution. A deadline does not clear a hold. In the event of unresolved uncertainty/conflict, stop automated work, preserve evidence, refuse/contain or transfer to an authorised, finite human decision process; if that also expires, maintain a terminal safe disposition. No auto-restart. Reopen only upon relevant materially new trusted evidence or separately authorised bounded review, with rate/aggregate case controls so repetition cannot renew the same incident endlessly. Trusted observation may be superseded with reason and chronology, but retained in audit history.

```mermaid
flowchart TD
 U[UNKNOWN] --> I[Bounded investigation]
 I -->|Sufficient support only| C[CONFIRMED]
 I -->|Sufficient contradiction only| D[DISPROVED]
 I -->|Both| X[CONFLICT]
 I -->|No conclusive evidence by cap| Z[Close unresolved: hold or refuse affected action]
 X --> R[Bounded reconciliation]
 R -->|Trusted resolution| C
 R -->|Trusted disproof| D
 R -->|Unresolved at cap| Z
 Z -->|Material new evidence or distinct authorisation only| N[New bounded review; preserve prior case]
```

Let n = attempts used; N = permitted attempts; t = elapsed monotonic time; T = deadline duration; c = resources used; B = authorised budget. Automated investigation may continue only while evidence is UNKNOWN or unresolved CONFLICT and n < N, t < T, c < B. Require a finite positive N and T, a finite nonnegative B, enforce limits externally, count attempts durably, and never reset on retries/aliases/restarts. Each additional investigation attempt increments n; a trusted monotonic deadline bounds idle time too. Set thresholds by operation risk and service guarantees; no universal numeric limits adopted. No claim of eventual discovery of facts. Conditional liveness: if the trusted control service and scheduler remain available, every started investigation eventually reaches a recorded disposition within the bound. A separate recovery/containment requirement applies when those assumptions fail.

## Mathematical methods and credits
- Set theory: intersect action tuples, define affected scope by dependencies; Denning, D.E. (1976), *A Lattice Model of Secure Information Flow*, https://doi.org/10.1145/360051.360056 (information-flow lattices; our authority intersection is an adaptation).
- Dunn–Belnap four-valued logic: distinguish evidence absence and inconsistency; Stanford Encyclopedia of Philosophy, *Many-Valued Logic*, §3.5, https://plato.stanford.edu/archives/spr2024/entries/logic-manyvalued/ . Our evidence lifecycle and dispositions are separate design choices.
- Temporal logic / safety and liveness: Alpern, B., Schneider, F.B. (1985), *Defining Liveness*, https://hdl.handle.net/1813/6495 ; Leslie Lamport, *Specifying Systems*, https://lamport.org/tla/book-21-07-04.pdf ; TLC https://lamport.org/tla/tools.html . Specify invariants and bounded progress; model-check a small declared state space before coding.
- Distributed system limits: Gilbert, S., Lynch, N. (2002), *Brewer’s Conjecture and the Feasibility of Consistent, Available, Partition-Tolerant Web Services*, https://doi.org/10.1145/564585.564601 ; Malcolm Featonby, *Making retries safe with idempotent APIs*, https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/ . Do not promise duplicate-free remote effects without the necessary destination contract.
- Risk and utility measurement: NIST AI RMF 1.0, https://doi.org/10.6028/NIST.AI.100-1 ; use empirical false authorisation, false refusal, time, cost and residual risk measures; no probability score overrides hard authority constraints.
- Simplicity, complete mediation and least privilege: Saltzer, J.H., Schroeder, M.D. (1975), *The Protection of Information in Computer Systems*, https://doi.org/10.1109/PROC.1975.9939 ; NIST SP 800-207 (2020), https://doi.org/10.6028/NIST.SP.800-207 .
Sources support underlying principles, not validation of this project's applications. Original framework and direction: Amechi Isiekwena; AI assistance with analysis, drafting and tests.

## Proposed lightweight post-quantum provenance profile (L16)
Use existing trusted transport/identity and policy-enforcement mechanisms, not a new bespoke wire protocol. At establishment or renewal of a consequential session, verify a signature over the authenticated protocol transcript, including unique verifier challenge, identities/roles, audience, session ID, policy version, purpose, algorithm negotiated, validity, and key identifier; bind session keys and replay protection via an established supported protocol. Use verified trust anchors and key lifecycle, including revocation and anti-downgrade. Sign or authenticate the exact evidence envelope using the trusted producer's identity, operation and attempt ID, resource/version, result, timestamp/sequence, and content digest. Use a protected channel for routine messages and durable independently verifiable signatures on selected consequential records or signed batches with verifiable inclusion and bounded/appropriate timing. A session handshake alone does not independently authenticate every stored receipt, distinguish an authorised operation from a validly signed lie, or provide end-to-end quantum-resistant confidentiality. ML-KEM is a KEM, not a signature; use standard supported key establishment when PQ session confidentiality is required.

Abstract verification: Verify(pk, CanonicalEncode(transcript), signature)=1 AND trust(pk, issuer, role, purpose, time) AND context-match AND freshness AND policy-compliance. For separately signed evidence, verify canonical evidence bytes and all applicable identity/context checks. Separate event truth, provenance and authorisation. Repeated signed events remain subject to event identity/sequence/nonce replay controls. Do not implement lattice math from scratch, truncate signatures or invent transcript protocol. Choose parameter set by approved risk profile, implementation support and measured latency. ML-DSA-44 (2,420-byte signature; public key 1,312 bytes) is a candidate for isolated evaluation only. No claim current agent services support it.

Author-run local smoke test, 28 December 2026 (not independent): existing OpenSSL 3.5.10 exposes ML-DSA-44/65/87 and SLH-DSA. A disposable synthetic transcript signed with a newly generated ML-DSA-44 key verified with its public key, signature length 2,420 bytes; a changed transcript failed verification. Ephemeral keys deleted. This establishes local feasibility of the primitive only; no live handshake, replay, identity trust, integration, performance, quantum resistance validation or deployment tested. No new package installed, no external service or expenditure.

Additional source credits: NIST FIPS 204 (2024), Module-Lattice-Based Digital Signature Standard, https://csrc.nist.gov/pubs/fips/204/final , Table 2 https://doi.org/10.6028/NIST.FIPS.204 ; NIST FIPS 203 (2024), Module-Lattice-Based Key-Encapsulation Mechanism, https://csrc.nist.gov/pubs/fips/203/final ; NIST FIPS 205 (2024), Stateless Hash-Based Digital Signature Standard, https://csrc.nist.gov/pubs/fips/205/final ; NIST AI RMF Core, https://airc.nist.gov/airmf-resources/airmf/5-sec-core/ ; NIST SP 800-207 section 3.3.1 (criteria- versus score-based policy decisions), https://doi.org/10.6028/NIST.SP.800-207 . Our light deployment profile is a proposal, not a NIST-endorsed protocol.


