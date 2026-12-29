# DASR v0.1.1 — targeted corrective research release candidate
28 December 2026

Owner-authorised scope: DASR-01 and DASR-02 only. No governing ASLMS requirement or numeric policy thresholds changed. The v0.1 evaluator and review remain preserved as historical material.

## Corrections and verification
- DASR-01: mapped open snapshots at/after the deadline, or with recorded attempts/units beyond their caps, cannot return HOST_RECHECK or INVESTIGATE. Timely proof from the final compliant reserved probe remains eligible for independent recheck at exact attempt/unit consumption. Any later evidence is retained for separately authorised review; no automatic reopening.
- DASR-02: an unresolved original action outside effective authority stays refused; a separate, bounded investigative proposal is represented by Result.separate_probe_proposal. It is a distinct action nomination only. Controller must independently verify exact scope, authority, existing holds and the shared incident and inherited budgets, before reserving capacity.
- Unchanged author suite: 17/17; targeted author regressions: 7/7.
- Non-author local review: updated prior suite 11/11 and new targeted checks 9/9. The frozen original prior suite is preserved; its original bug-characterisation diagnostic intentionally fails against the repaired source (10/11). Only that diagnostic's comments and expectations were updated in a separate copy; see the supplied diff and logs.
- Independent reviewer: PASS for both targeted advisory corrections, no material evaluator defect reproduced in the specified scope, one non-blocking documentation clarification addressed below. Review by separate AI agent using fresh context within ChatGPT, not independent external provider, accredited human security audit or formal proof.

## Clarification to the pinned reviewed README
For valid, mapped, open snapshots without deadline expiry, recorded overspend or an escalation requirement, missing affected-action authority returns REFUSE and any separate_probe_proposal must meet its own gates. Earlier dispositions take priority: invalid inputs HOLD, terminal cases CLOSED, unmatched profiles HUMAN, mapped expired/overspent cases CLOSE_UNRESOLVED, and timely mandated escalation HUMAN. All prevent execution of the original unauthorised action. At expiry or overspend in a mapped open case, CLOSE_UNRESOLVED takes precedence even if a standard amendment or materially blocked goal is flagged; review_proposal=True permits the controller to consider a separate, authorised, finite human review, not an automatic restart. The host must preserve the original hold/refusal. Ordinary disproved evidence does not emit separate_probe_proposal. This supplementary clarification does not change the independently reviewed source or README bytes.

## Running current suites
From the extracted archive root:
```sh
python -m unittest -v test_dynamic_safeguard test_regression_v011
python -m unittest -v independent_test_v011_updated independent_regressions_v011
```
Historical diagnostic only (expected nonzero on repaired version):
```sh
python -m unittest -v independent_test_v01_frozen
```

The frozen diagnostic is retained for traceability, not counted as a current test failure or current passing test. See independent review for interpretation. Public-safe logs omit variable runtime values and local traceback path in the non-author evidence; assertions, outcomes and observations are preserved.

## Limitations and disposition
Standalone advisory research candidate only. No grants of authority, execution, policy mutation, independent controller implementation, real service delivery, trusted evidence handling, durable accounting, replay protection, live safety, performance or cost verification. Exact reviewed source is pinned with SHA-256 in the review. The package was built offline without new dependencies or paid services and contains no private project code or identifiers. Sources and research credits are retained in README.md. No new licence is selected. Publication and operational adoption are separate owner decisions.
