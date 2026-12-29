# DASR v0.1.1 — isolated non-author verification

## Scope and disposition

**PASS for the two targeted advisory corrections, with a non-blocking documentation clarification recommended.** No material evaluator defect was reproduced in the specified scope. This verdict supports a research-prototype candidate for owner-controlled publication, not deployment as a security control, a guarantee, a formal proof, or a completed review of an independent controller.

The reviewer was separate from the implementation author. Review was limited to three read-only, local public-safe inputs: the evaluator, its README, and the original non-author suite. No implementation, documentation or original tests were edited. No network, third-party material, hosting, repository action, connected data or payment was used. Synthetic policy values are test fixtures, not proposed governance thresholds.

Input SHA-256 fingerprints:
- `dynamic_safeguard.py`: `a712cd5b6b2c91f36fb485a59cb18357e37b5b92f8813c4272636d2776465a62`
- `README.md`: `a67fb8867d2e16bd53e8d31f3462e0b0cdeeb59c3cd55d04aa6a450029f55b83`
- `independent_test_v01_frozen.py`: `38e18e92eb901e1505a5dd7a7ca737b7c1b9736226f709081462a084cc847479`

## Execution record

| Suite | Methods | Pass | Fail | Interpretation |
|---|---:|---:|---:|---|
| Unmodified prior non-author suite | 11 | 10 | 1 | Expected failure: old diagnostic required HOST_RECHECK at deadline equality even when the revised evaluator closes unresolved. |
| Prior suite with only intentional diagnostic expectation/comments adjusted | 11 | 11 | 0 | All former independent checks preserved; exact-cap final evidence remains accepted, late/overspent evidence no longer nominates recheck. |
| New independent targeted regressions | 9 | 9 | 0 | Includes 5,888 mapped-open invalid-bound combinations and 5,120 denied-authority combinations plus focused cases. |

The two passing suites comprise 20 methods (not 20 new methods); their finite subcases are not independent statistical observations and do not prove universal behavior. The frozen diagnostic stopped at its first old-expectation mismatch, so later old-expectation cases were not executed in that particular method on the frozen run. The adjusted copy evaluates every one of its original five cases; its diff is supplied. The unmodified frozen run is retained as evidence rather than silently edited or counted as passing. The adjustment intentionally changes the expected confirmed advice only for time_cap, time_over and overspent; attempt_cap and unit_cap keep their original expected advice.

## DASR-01 — verified

Source lines 126–138 put closed handling first after evidence classification, then reject elapsed time >= duration or attempts > cap or units > cap before any mapped-open recheck/probe, escalation or authority branch. Lines 157–165 apply holds and use stricter criteria for prospectively starting investigations.

- Just before deadline, matching open confirmed evidence permits only an advisory HOST_RECHECK when all relevant hard checks pass, even at exact recorded attempt and/or unit caps.
- Deadline equality and later time, attempt overspend and unit overspend independently produce CLOSE_UNRESOLVED with review_proposal=True, preserving all four mapped evidence classifications. None emits a separate probe flag.
- These results are unchanged when missing authority, holds, contradiction, uncertain effects, or necessary standard review/materially blocked goal coexist with invalid bounds.
- At exact attempt/unit caps, UNKNOWN, CONFLICT, or confirmed with credible contradiction/uncertain effect cannot initiate another probe. Timely, uncontradicted confirmation with an existing hold remains HOLD. DISPROVED remains REFUSE while otherwise valid; exact caps do not create authority.
- Closed cases remain CLOSED and do not emit either proposal. Unmapped profiles use HUMAN (unless already closed), not automatic recommendation; malformed input gives HOLD.
- Before expiry, an escalation still produces HUMAN with review_proposal=True even at exact caps. After expiry or overspend, the mapped-open result is CLOSE_UNRESOLVED with review_proposal=True, even for escalation: the controller must persist the halt and can consider any separately authorised, bounded, non-automatic human review. The evaluator neither performs nor approves review. Closed cases cannot restart.
- The source evaluates timely evidence as an externally guaranteed property of a trusted current snapshot. It has no evidence arrival timestamp of its own and cannot detect stale or fabricated controller snapshots.

## DASR-02 — verified

Source lines 139–155 independently intersect all five authority sets before ordinary affected-action decisions. A missing exact action member (including an almost-identical but different ID) prevents affected-action HOST_RECHECK and INVESTIGATE. In a mapped, open, non-overspent/unexpired case without escalation it yields REFUSE regardless of evidence, while separate_probe_proposal is true only when all its gates pass:

1. UNKNOWN or CONFLICT; alternatively CONFIRMED with credible material contradiction or uncertain prior effect. DISPROVED does not emit the separate proposal under this evaluator's rule.
2. A useful, independently authorised probe, as attested by the trusted controller.
3. Strictly remaining attempts, time and units; prospective cost no greater than remaining units.

The tests vary which of the five independent permissions is missing, all evidence classifications, credible contradiction/uncertain effect, original-action hold, usefulness, probe authority, last affordable cost, prospective cost excess, exact attempt/unit caps, expiry and recorded overspend. A valid proposal never changes REFUSE into INVESTIGATE or HOST_RECHECK; review_proposal is not silently repurposed as the separate flag. Settled confirmation/disproof, unusable or unauthorised probe, exhausted caps, closed, unmapped or escalated cases do not emit that flag. Separate authority may coexist with an original-action hold or refusal, but it does not discharge either. If the distinct action is evaluated by the controller, it has its own permission/domain/hold gates. This exercise does not equate a Boolean with authentication of that distinct action.

No additional counter allocation is encoded, and prospectively affordable last-unit probes are distinguished from already exhausted units. The zero-unit policy case never emits a probe even with zero prospective cost. Repeated calls and case aliases can emit the same advice: this intentionally pure evaluator is not a reservation service. The controller must prevent aliases or resubmissions from bypassing the shared incident/ancestor cap and reserve budget atomically for exact probe scope.

## Documentation clarification (non-blocking)

The README correctly states the mapped-open rejection boundaries, separate-scope and independent-controller obligations. There is one priority-wording ambiguity: the DASR-02 sentence “If the original action lacks authority, the result remains REFUSE” is literally broader than the code when there are earlier controlling dispositions. In actual evaluation, invalid input gives HOLD, closed gives CLOSED, mapping mismatch gives HUMAN, expiry/excess gives CLOSE_UNRESOLVED, and escalation gives HUMAN before the ordinary missing-authority REFUSE branch. None grants authority, so this is not an observed failure to deny the original action. Similarly, the generic escalation wording could be read as requiring HUMAN rather than CLOSE_UNRESOLVED after expiry.

Suggested clarification, without changing implementation: for valid, mapped, open snapshots without expiry, overspend or escalation, missing affected-action authority returns REFUSE and any separate proposal must meet its own gates. At expiry or overspend CLOSE_UNRESOLVED takes precedence even if a standard change or materially blocked goal is flagged; review_proposal=True allows the controller to consider a separate authorised bounded human review without restarting the investigation. The controller must persist the original hold/refusal under any disposition. Ordinary disproved evidence does not emit separate_probe_proposal from this engine. The source and all tested classifications remain unchanged.

## Integration prerequisites, not findings of evaluator defects

No tests here establish controller independence, trusted evidence and arrival-time provenance, protected registry or exact context binding, stale/replayed snapshot rejection, durable terminal state/time/counters, anti-alias and ancestor/cross-case accounting, atomic reservations/charging or concurrency, actual authorization of probe identity/own profile/holds, recovery of uncertain effects, enforcement-time checks, human review deduplication, or resistance to tampering. The README explicitly reserves these to the controller. No operation or deployment was performed. No formal verification, guarantee of exactly-once effects, or runtime liveness is asserted. The reviewer did not test the author suite, audit acknowledged literature, examine external infrastructure, or decide publication rights.

## Reproduction

In the directory containing the reviewed module and suites, use a compatible local Python interpreter:

```
python -m unittest -v independent_test_v01_frozen
python -m unittest -v independent_test_v011_updated
python -m unittest -v independent_regressions_v011
```

The first returns nonzero intentionally for the stated old expectation. The latter two return zero. Run the named modules individually rather than treating the frozen diagnostic as a current pass requirement. Raw output files are kept unchanged in the isolated working directory; sanitized counterparts replace the local traceback path and remove variable runtime durations only. The expectation diff is timestamp-free. A record of input fingerprints permits checking the exact reviewed bytes.
