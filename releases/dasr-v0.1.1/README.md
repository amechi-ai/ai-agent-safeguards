# Dynamic Agent Safeguard Reasoning — standalone proposal v0.1.1
28 December 2026 | Research prototype, not a production security control.

Original framework, research direction and owner-approved logic: Amechi Isiekwena (@amechi-ai).
New public-safe implementation drafted and author-tested with ChatGPT/Codex.
No private infrastructure, identifiers, integrations, credentials, or live data are included.
This is a new additive reference, not a reproduction of any operational adapter.

## Purpose
An agent encountering an unexpected issue can propose a precise proposition, a relevant existing rule, an evidence-gathering step or a compliant alternate route. The decision service evaluates the proposal under an unchanged approved policy. The agent must not be its own authority or evidence verifier. An unfamiliar situation is not automatically an unfamiliar policy category: use an existing approved profile when the trusted controller confirms its applicability, otherwise refer the gap for human review. Do not invent a new profile.

## Dynamic response (not dynamic authority)
1. Record novel issue and affected action, exact proposition and original goal. Preserve existing evidence and holds. Do not repeat uncertain consequential effects.
2. Agent proposes relevant rule and evidence to collect; controller maps the issue to a pinned, previously approved evidence profile. If none fits, refer to human review.
3. Compute P and N independently: each requires every mandatory criterion of its respective approved profile. P,N = (1,0) confirmed, (0,1) disproved, (0,0) unknown, (1,1) conflict. A credible material contradiction blocks a recommendation even if not sufficient for formal disproof.
4. Effective authority is the intersection of owner, parent, task, system and destination permissions for the exact action tuple. No evidence state creates authority.
5. If unresolved, recommend only a useful, separately authorised probe within durable bounds n<N, elapsed<T, c<B and prospective cost <= B-c. Control service must reserve capacity atomically before the probe. No automatic effect retry. No loop solely to obtain a desired answer.
6. Agent may propose a narrower or alternate method that meets the original goal. The controller assesses that method as a distinct action with its own appropriate profile, dependencies, permissions, budget and existing holds. Do not treat a different ID as a new budget or a release of the original hold. Unaffected work continues only after its own checks.
7. Re-evaluate under the same policy when material trusted evidence arrives within bounds. Preserve observations and decision history; do not erase contrary evidence. If no useful compliant path exists, or bounds expire, persist a terminal unresolved disposition. Unknown remains unknown; conflict remains conflict.
8. If changing a standard is necessary or the approved goal remains materially blocked after compliant alternatives, seek authorised human inspection. Record proposal and evidence. Human review has its own external time limit and safe default. Only prospective, versioned, authorised policy amendments after necessary review may change governing criteria.

Illustration:

    New issue -> classify with existing rule -> evaluate evidence
                    |                              |
                    | no applicable rule           +-- confirmed -> independent host recheck
                    v                              +-- disproved -> refuse affected action
               human review                        +-- unknown/conflict -> bounded probe
                                                          |        |
                                             material evidence     cap/no useful path
                                                   |               |
                                              re-evaluate       close unresolved

The model cannot guarantee truth will become available; it specifies finite investigation under availability assumptions. A human decision is not a waiver of superior constraints.

## v0.1.1 targeted verification corrections

**DASR-01: lifecycle boundary.** The evaluator refuses to nominate HOST_RECHECK or INVESTIGATE on a mapped open snapshot with elapsed time at or beyond the deadline, or recorded attempts or units above their caps. It returns CLOSE_UNRESOLVED (preserve the affected hold and evidence; the unresolved disposition concerns permission, not necessarily factual truth). An exact attempt or unit cap is not overspending: valid evidence from the final properly reserved attempt may be accepted before the deadline, provided all other hard checks pass. No further probe can be nominated when any cap is reached. The host must deliver a current, trusted snapshot; evidence must have been verified and available by that snapshot, and the trusted enforcement point must independently recheck deadline, effect and holds. Evidence available only after expiry is retained for separately authorised, bounded review, never an automatic reopening. Terminal cases remain terminal. No policy thresholds are changed.

**DASR-02: separate investigative scope.** If the original action lacks authority, the result remains REFUSE. A new advisory Boolean, separate_probe_proposal, may be true only for an unresolved evidence/effect issue with a useful, independently authorised next probe inside the existing case bounds. It proposes evaluation of a distinct investigative action, not an INVESTIGATE result or permission to execute it. The host must independently check the exact probe's own five-part authority, approved profile, existing holds and shared incident/ancestor budget, and atomically reserve capacity before any probe. No new incident, budget reset, effect retry, authority delegation or release of the original refusal is implied. If any gate fails, no such proposal is emitted. An authorised, materially blocked goal or necessary standard amendment still goes to human review. Probe authority is independent from authority to execute, propose or approve the affected action.

## Files and execution
- dynamic_safeguard.py: pure immutable-input advisory engine, standard-library Python 3.10+.
- test_dynamic_safeguard.py: synthetic examples and finite combinatorial invariant check.
- TEST_RESULTS.txt: author-run output, not independent evidence.

Run offline: python -m unittest -v

Example synthetic scenario (numbers and criteria are illustrative, NOT default governance thresholds):

    from dataclasses import replace
    from test_dynamic_safeguard import P, S
    from dynamic_safeguard import assess
    print(assess(P, replace(S, support=frozenset())))
    print(assess(P, replace(S, support=frozenset(), now_tick=10)))
    print(assess(P, S))

First result recommends one bounded probe; second closes unresolved; third recommends host recheck. None grants permission.

## Required independent-controller contract (not implemented here)
- Agent input is untrusted. It may submit proposals, not Snapshot, Policy, evidence-verification booleans or counters. A trusted independent controller constructs these from verified protected records. Dataclass immutability is a programming convenience, not a security boundary. Do not import/evaluate arbitrary agent code in that controller.
- Load approved policy from a protected registry, pin version and profile; bind case, action, proposition, subject, resource/version, purpose, authority and evidence to that exact context. Require origin, integrity, freshness, replay and independence checks according to existing approved controls. This prototype models accepted criterion IDs, not raw proof or numerical calibration. No default thresholds. Verified criteria must reflect all mandatory checks and any approved quantitative thresholds.
- Authenticate actors, check exact effective authority, all inherited budgets, existing safeguards, dependencies, holds and destination conditions independently at actual enforcement point. A HOST_RECHECK result is only an advisory nomination; no output from this module grants authority.
- Durable case/incident identity and alias controls, cumulative ancestor and cross-case caps, trusted time across restart, immutable audit history, compare-and-set or equivalent concurrency control, atomic reservation and charging, trusted scheduler, stale snapshot rejection, and reconciliation/recovery for uncertain effects are essential. Controller must make disposition and reservations durable, enforce attempt deadlines and block duplicate/resubmitted work. The pure evaluator does none of this. Reopening is a separate controller decision based on genuinely material new trusted evidence or separately authorised review, with aggregate anti-loop controls; not a reset.
- An INVESTIGATE result is a request, not permission. Independently verify exact probe scope and its authority; do not execute or retry the affected business action. Controls on affected action may be different from controls on an investigative probe. A closed or held action stays held until independently and legitimately resolved.
- CLOSE_UNRESOLVED and HUMAN must stop autonomous investigation of the affected action and be durably recorded. Human review must be authorised, bounded, and deduplicated. Refusal/hold default on failure to establish trusted state; never fail open.
- Distinguish authentication, permission, observed effects and delivery acknowledgement. No claim of exactly-once remote effect, runtime liveness, or complete security. L16 post-quantum provenance remains a separately gated proposal; no new crypto protocol or unsupported claims here.
- For autonomous deployment: independently review controller binding, concurrency, restart, stale/replayed snapshots, tampering, capability limits, unresolved prior effect, resource accounting, scope aliases, goal blockage, evidence lineage, alternative-route side effects and human approval. Test adversarially, in shadow mode and isolated synthetic fixtures, before any effectful adoption; existing controls must remain intact.

## Agent incident proposal template (data only)
- issue_id / original_goal / affected action and dependencies
- precise proposition / observed evidence references / contradiction references
- existing rule/profile candidate and rationale / missing mandatory criteria
- proposed next probe with resource estimate OR compliant alternative method
- suspected standard gap (if any) / why goal is materially blocked / attempted alternatives
- requested human decision, if needed
The eventual controller disposition, approval, evidence validation and counter values must come from trusted external state, not this proposal. Retain assessed incident patterns as advisory lessons; agents may retrieve them for future proposals, never as new authority or silently amended policy. Any durable change to the decision rules requires authorised human review.

## Test scope and limitations
The unchanged 17 original author test methods include 512 combinations of hard candidate-recheck conditions with goal escalation otherwise disabled. Additional v0.1.1 regression tests check exact-cap final evidence, expiry/overspend, and separately scoped probe proposals. Independent test evidence is reported separately. These are local, deterministic synthetic tests; they do not establish runtime integration, durable limits, authenticity, independent execution, or that all possible issues are safely handled. No new dependencies or paid services needed for this prototype; operational cost is not measured. Compliant alternate actions are separately evaluated, not autonomously discovered or executed by the module.

## Acknowledgements and traceability
Based on ASLMS L01–L15 in the public research release:
https://github.com/amechi-ai/ai-agent-safeguards/tree/main/releases/research-v0.3.1
See its ASLMS.md and ACKNOWLEDGEMENTS.md, and original source register, for full earlier credits and AI-assisted review history. Underlying ideas:
- Dunn–Belnap four-valued logic (see Stanford Encyclopedia of Philosophy, Many-Valued Logic, https://plato.stanford.edu/archives/spr2024/entries/logic-manyvalued/): independence of support and contradiction. Our application and lifecycle decisions are design adaptations.
- Dorothy E. Denning (1976), A Lattice Model of Secure Information Flow, https://doi.org/10.1145/360051.360056 : authority intersection adaptation, not a reproduction of the lattice model.
- Bowen Alpern and Fred B. Schneider (1985), Defining Liveness, https://hdl.handle.net/1813/6495 ; Leslie Lamport, Specifying Systems, https://lamport.org/tla/book-21-07-04.pdf : distinction between safety and conditional progress.
- Jerome H. Saltzer and Michael D. Schroeder (1975), The Protection of Information in Computer Systems, https://doi.org/10.1109/PROC.1975.9939 ; NIST SP 800-207, https://doi.org/10.6028/NIST.SP.800-207 : independent mediation, least privilege.
- Malcolm Featonby, Making retries safe with idempotent APIs, https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/ : uncertain effects and stable retry identity.
- NIST AI RMF 1.0, https://doi.org/10.6028/NIST.AI.100-1 : risk-aware evaluation and lifecycle governance.

These sources are credited from the existing research register; no new empirical replication, endorsement, independent review or formal proof is asserted.
Licence/publication decision reserved to the owner.
