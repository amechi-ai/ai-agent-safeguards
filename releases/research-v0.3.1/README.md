# AI Agent Safeguards — qualified research release v0.3.1
**Release candidate, 28 December 2026 | Amechi Isiekwena (@amechi-ai)**

This standalone research release supplements the earlier public Agent Authority and Collaboration Safeguards v0.4 and the subsequent v0.5.1 design. The framework version and Implementation Test Kit version are separate sequences. It is not a production security product, third-party certification, or permission to deploy. The owner-approved research freeze does not itself authorise publishing this package.

## Start here
- [Framework v0.5.1](SG-ITK-v0.3.1/kit/spec/FRAMEWORK.md), [behavioural protocol](SG-ITK-v0.3.1/kit/spec/PROTOCOL.md), [operations](SG-ITK-v0.3.1/kit/spec/OPERATIONS.md).
- [ASLMS — logical and mathematical standard](ASLMS.md): approved L01–L14, owner-directed L15, proposed L16; see bounded uncertainty diagram. No automatic weakening of the existing framework.
- [Implementation evaluation plan](SG-ITK-v0.3.1/kit/spec/EVALUATION_PLAN.md) (37 scenarios and 18 variants), [implementation tests](SG-ITK-v0.3.1/kit/spec/IMPLEMENTATION_TESTS.md), [coverage](SG-ITK-v0.3.1/kit/coverage.json).
- [Verification and limitations](VERIFICATION.md), [operational adoption conditions](ADOPTION.md), [source and contributor acknowledgements](ACKNOWLEDGEMENTS.md).
- [Frozen original test kit archive](AI_Safeguards_Implementation_Test_Kit_v0.3.1.zip), also extracted under SG-ITK-v0.3.1 for code review. Both contain the same verified candidate bytes. Historical relative links to the v0.4 materials resolve against the [original public repository](https://github.com/amechi-ai/ai-agent-safeguards/tree/a2de0119e6a160695944701f4c45892eb1745ce7). Earlier documents are preserved as historical evidence; their review-candidate labels refer to that stage.

## Reproduce the local core probes
Use an isolated disposable environment, Python 3.11+ with SQLite deserialize support, standard library only, no real accounts or credentials; independently pin a trusted interpreter, launcher and expected manifest before execution. Verify the archive:
```sh
sha256sum AI_Safeguards_Implementation_Test_Kit_v0.3.1.zip
# expected df0a1398248f14fd3d7311da60cd9edecaeca47ddde00911352490af2e68b30f
cd SG-ITK-v0.3.1
sha256sum verify_and_run.py kit/SHA256SUMS
# launcher b65041770342257f30660cec5c466e2c7ca90737f5a06cb3708004f7bc729ec7
# manifest e28caf4e01b6b061a82d2b41c31432fae5e7ea95001d015ec30f4d9047875fa4
python3 -I -B verify_and_run.py kit --pin e28caf4e01b6b061a82d2b41c31432fae5e7ea95001d015ec30f4d9047875fa4 --out ../fresh-run
```
Expect exit 0 only when every selected local assertion matches. Exit 2 denotes failed assertion; exit 3 denotes inconclusive setup; use the report for details. Output directory must be fresh and outside kit. The same-account hashes prove byte consistency, not independent provenance. Consult the kit README for supplementary author-run tests. Do not alter the frozen tree to make a test pass. Run adversarial probes solely on disposable synthetic fixtures.

## Release positioning
Independent Claude execution matched 37/37 local scenarios (1,680 assertions), 45/45 W1/W2, 12/12 earlier residual and 26/26 supplementary checks. Independently devised probes matched **45/52**, seven differences characterised. Gemini's earlier v0.3 review was static only. Full-service evaluation: NOT RUN. Important qualifications remain, including trusted-clock rollback on restoration, incomplete effect attribution, conservative holds and shared fixture trust boundaries. See VERIFICATION before using any result.

## Rights and publication
[LICENSING.md](LICENSING.md) preserves the current no-licence-selected position. No new licence is applied and no third-party reviewer material is purportedly licensed. This release is intended for an additive GitHub release directory, not overwriting historical results. No public commit, release or production deployment is made by preparing these files.
