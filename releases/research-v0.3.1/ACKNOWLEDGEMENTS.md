# Sources, acknowledgements and rights
Original framework and research direction: **Amechi Isiekwena (@amechi-ai)**. Originating article: [The AI Swarm: So Good at Being Bad](https://www.linkedin.com/pulse/ai-swarm-so-good-being-bad-amechi-isiekwena-opfmc). Original public repo baseline: [v0.4 review pack at a2de0119](https://github.com/amechi-ai/ai-agent-safeguards/tree/a2de0119e6a160695944701f4c45892eb1745ce7).

**AI contributions**: OpenAI ChatGPT/Codex supported research synthesis, design, code, local verification and consolidation. Perplexity contributed earlier research and diagnosis; Anthropic Claude provided prior independent AI-assisted review and residual probes, and fresh independent source-informed execution of v0.3.1. Google Gemini identified missing-input issues in a separate blind static review of v0.3. This is attribution to AI-assisted work, not endorsement or accredited audit. The historical source register A2 was withheld during blind assessment; this acknowledgement supplies reviewer attribution without publishing private transcripts or third-party raw work. Unpublished implementation observations supplied practice evidence; no identifying details or underlying private records released.

## Complete source registers
- [Original v0.5.1 sources](SG-ITK-v0.3.1/kit/spec/SOURCES.md): A1/A2, I1–I7, V1, G1–G6, R1–R5, practice evidence; original authors, dates, links, methodology, limits and traceability are retained. Prior research cutoff 24 December 2026. These sources were relied on in the earlier design; this preparation does not independently reverify their current availability or replicate cited empirical findings.
- [ASLMS mathematical methods and source credits](ASLMS.md#mathematical-methods-and-credits): Denning, Dunn–Belnap (via Stanford Encyclopedia of Philosophy), Alpern/Schneider, Lamport, Gilbert/Lynch, Featonby, Saltzer/Schroeder, NIST AI RMF and zero trust. [Proposed L16](ASLMS.md#proposed-lightweight-post-quantum-provenance-profile-l16) credits NIST FIPS 203, 204, 205 and AI RMF core.
- [Approved corrective requirements](SG-ITK-v0.3.1/kit/APPROVED_REQUIREMENTS.md): specific source-to-work-item traceability.

## Additional sources used in individual corrective assessments
| Source | Relevance to the design |
|---|---|
| [Microsoft Azure Architecture Center — Idempotent Consumer pattern](https://learn.microsoft.com/en-ca/azure/architecture/patterns/idempotent-consumer) | P17: durable receive vs assessed distinction, duplicate processing. |
| [AWS SDK for Python — Work with Amazon SQS messages](https://docs.aws.amazon.com/sdk-for-python/v4/guide/sqs-message-operations.html) | P17: processing success before deleting delivery; analogue, not deployment decision. |
| [Microsoft Azure Architecture Center — Retry pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/retry/) | P15: timeout is not evidence that no effect occurred. |
| [Malcolm Featonby — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) | P20, canonical identity, stable semantic request and replay. |
| [NIST SP 800-53 Rev. 5](https://doi.org/10.6028/NIST.SP.800-53r5) | AU-3, AU-4, AU-5, AU-6, AU-8, AU-9, CP-10, SI-7: audit content, capacity, failure, assessment, time, protection, recovery and integrity. |
| [NIST SP 800-207](https://doi.org/10.6028/NIST.SP.800-207) | Independent enforcement and evidence boundary; policy enforcement, zero trust. |
| [PEP 552 — Deterministic pycs](https://peps.python.org/pep-0552/) and [Python command-line documentation](https://docs.python.org/3/using/cmdline.html) | P21: interpreter bytecode semantics and source inventory controls. |

Sources support underlying principles, not the correctness of the specific application. Numerical benchmark results are context-bound; no inference of comparable security, utility or overhead for this implementation. No source licences or third-party rights are altered; licence selection remains an owner decision. Raw review artifacts and private identity/session records are not part of this distribution.
