# DASR v0.1.1 — publication freeze

**28 December 2026 | Owner-approved research-only publication.**

This release freezes the exact reviewed Dynamic Agent Safeguard Reasoning (DASR) v0.1.1 package as a standalone companion to the existing AI Agent Safeguards research framework. It does not replace that framework or modify its governing standards. The preserved README and release notes contain historical pre-publication wording; this record documents the subsequent owner approval.

- [Frozen ZIP](Dynamic_Agent_Safeguard_Reasoning_v0.1.1.zip) SHA-256: `2fb7dd9c8453548f3f895a7fc4653fce5a014029d181b1e98f78fc435d4c079c`.
- [Reviewed source](dynamic_safeguard.py) SHA-256: `a712cd5b6b2c91f36fb485a59cb18357e37b5b92f8813c4272636d2776465a62`.
- [Manifest](SHA256SUMS.txt) covers the 14 other archived files; this publication record is supplementary and outside the unchanged ZIP.
- [Release notes and clarification](RELEASE_NOTES.md); [independent review](INDEPENDENT_REVIEW_v011.md).
- Publication recheck: all 44 current unittest methods passed from a fresh local extraction; all archived checksums matched. The historical frozen diagnostic (10/11) intentionally expected the old defect and is retained separately with its diff and explanation. The non-author reviewer passed 20 current methods including 11,008 newly enumerated boundary/authority combinations. These are synthetic proof-of-behaviour checks, not a formal proof or statistical security estimate.

## Attribution and source lineage

Original research direction and framework: Amechi Isiekwena (@amechi-ai). OpenAI ChatGPT/Codex assisted with the new standalone reference code and tests, and a separate fresh-context AI reviewer within ChatGPT designed and executed the non-author verification. This is not an external-provider or human security audit, endorsement, or independently replicated result of the cited literature.

The [reviewed README](README.md#acknowledgements-and-traceability) credits the specific mathematical and governance foundations, including J. Michael Dunn and Nuel Belnap (four-valued logic), Dorothy E. Denning (information-flow lattice model), Bowen Alpern and Fred B. Schneider (safety and liveness), Leslie Lamport (specification), Jerome H. Saltzer and Michael D. Schroeder (protection principles), Malcolm Featonby (safe retries), and NIST SP 800-207 and AI RMF 1.0. The citations and links are retained in the exact reviewed package. For the full earlier research and AI-assisted review credits see the [ASLMS](../research-v0.3.1/ASLMS.md), [acknowledgements](../research-v0.3.1/ACKNOWLEDGEMENTS.md), and [source register](../research-v0.3.1/SG-ITK-v0.3.1/kit/spec/SOURCES.md). Earlier contributions are credited for their original scope; no claim is made that their authors or prior reviewers verified DASR.

## Scope and rights

This is advisory research code only. It does not grant permissions, execute actions, establish evidence authenticity, implement durable counters and replay protection, perform atomic reservations, enforce holds, or establish controller independence. These obligations remain external; no live integration, operational readiness, security certification, post-quantum implementation or production cost claim is made. No new paid services were used for the local preparation and verification. See the [review](INDEPENDENT_REVIEW_v011.md) for limitations and the [repository licence status](../../LICENSING.md); publication does not select or change a licence or grant additional reuse rights.

Future corrections should be issued as separately versioned releases, supported by material evidence and targeted verification rather than overwriting this frozen package.
