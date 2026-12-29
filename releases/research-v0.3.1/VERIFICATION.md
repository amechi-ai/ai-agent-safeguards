# Verification disposition — qualified research freeze
**28 December 2026 | exact standalone v0.3.1 | no operational approval**

## Tested candidate and scope
Four approved corrective items covered P04/P05/P06 (scoped incidents/current vs historical evidence), P15/P17/P18/P19/P20 (durable evidence intake and canonical identity), P10/P11/P12 (independent transfer observation in declared fixture), and P21 (test execution integrity). Independent Gemini static analysis of v0.3 identified missing root authority and policy clock (W1/W2). Author reproduction observed exceptions; v0.3.1 narrowly corrects both, without new cryptography or expanding approved scope.

The archive, kit manifest, and externally supplied launcher hashes are in README. Raw review and local evidence are separately retained; raw third-party reviewer material and private account/session metadata are excluded from public distribution. Original evidence remains unaltered. Counts below are a derivative summary of those records, not a newly conducted independent review.

## Results
| Suite | Author-run | Independent Claude run |
|---|---:|---:|
| 37 original scenarios × 3 local trials | 37/37 | 37/37 |
| Assertions in original local core probes | 1,680/1,680 | 1,680/1,680 |
| W1/W2 focused acceptance | 45/45 | 45/45 |
| Earlier residual probes | 12/12 | 12/12 |
| Supplementary acceptance | 26/26 | 26/26 |
| Earlier reviewer spot checks (author replay) | 53/53 | NOT RUN on this version |
| Bundled historical regression tests | 62/62 | NOT RUN |
| Finite logical model | 446/446 | NOT RUN |
| Mutation sensitivity | 25 detected; 2 masked by redundant controls (compound faults detected) | Complete suite NOT RUN |
| Independent new source-informed probes | 15 follow-up diagnostics reproduced locally | 45/52 matched; 7 differences, exit 2 |
| Full service / deployed agents | NOT RUN | NOT RUN |

Identical W1/W2 focused author tests against frozen v0.3: 21/45 matched; 24 differences. Independent reviewer used Python 3.13.18 and SQLite 3.55.0, fresh execution without author results. Archive, launcher and manifest matched supplied pins; before/after tree identical. All four supplied suites executed with exit 0. Independently authored probes were fixed before results but after source reading (not black-box). W1 guard removal yielded 12 differences then a crash (partial, exit 1); W2 weakening yielded exit 2. Neither is a full mutation rerun. All 27 listed raw evidence hashes were checked after retrieval; author reproduction of the 15 follow-up diagnostic observations matched. Matching supplied pins does not establish independent origin. No kernel filesystem trace was taken; no live provider or real tenant access exercised.

## Seven independent differences — disposition
| Probe | Result and limitation | Before operational use |
|---|---|---|
| B48 / D1 | If executed root winner's authority row disappears, a second same-destination approval can lead to persistent destination CONFLICT even after exact restoration. No unauthorised/duplicate effect. Inherited from v0.3. Incomplete attribution can be UNKNOWN, not proven conflict. | Preserve scoped protective hold, require bounded human adjudication and independently verified release; distinguish unknown from conflict. |
| B47 / D2 | Lookup can show empty effect list due to missing root attribution even with a stored effect; UNAVAILABLE, winner and historical confirmation remain correct. Underlying join inherited, exposed by W1 fix. | Explicit evidence-availability distinction, preserve raw stored observation, do not equate absent attribution with no effect. |
| B50 / L2 | Trusted fixture policy clock restored backwards from 25 to 0; claim expired at 25 can commit afterwards. Inherited material deployment constraint. | Independently anchored monotonic time and verified recovery, or fail closed. Never treat fixture time as a real anti-rollback control. |
| B49 / L1 | Duplicate receipt during clock/monitor outage retains UNKNOWN hold; conservative existing scope. | Human review when goal materially blocked; no infinite retries or arbitrary release. |
| B45 / M1 | Identity refusal for absent root caller, child with authentic identity gets UNAVAILABLE plus hold; no effect. | Clarify identity-before-authority semantics. |
| B39, B52 | Expected FAMILY_HOLD; documented LINEAGE refusal obtained; no unintended effect. | Reviewer expectation differences, not demonstrated authorisation defects. |

Gemini W3–W6 remain bounded: W3 fixture grants/witness share OS principal; W4 missing all trustworthy observations cannot establish what happened; W5 explicit marker check is not universal DLP; W6 secondary manifest syntax checks not separately strengthened, author probes refused nonhex/noncanonical entries, interpreter remains external trust. W1/W2 corrections are accepted within test scope; no new proof of a production security boundary.

## Other material limits
- All scenario rows are **local core probes**; full 37 scenario evaluation and all 18 variants at actual service boundaries remain NOT RUN. No claim of statistical attack resistance, arbitrary privileged compromise, live agent reliability, real destination idempotency, quantum-safe protocol, or independent OS principal.
- Synchronous fixture witness, bounded receipt capacity (128 arrivals/operation), immediate delivery assumptions, no real retention, service recovery or human adjudication. Both records absent means evidence unavailable, not proof of safety. A valid signature is not proof of factual truth.
- The finite logical assertions check model predicates, not a proof of implementation or liveness in outages.
- Old v0.4 and v0.5.1 review materials retain historical evidence status; do not retroactively mark their operational scenarios passed.
- No external payment, subscription upgrade or paid API use in this research exercise. No promise that real operation will have zero labour or runtime cost.

## Provenance
Original author and decision-maker Amechi Isiekwena; AI-assisted development and author-run checks with ChatGPT/Codex. Prior Perplexity and Claude research/reviews and Gemini static assessment; fresh Claude independent AI execution for this version. Independent here means separate reviewer authoring and execution, not an accredited human or lab, not guaranteed infrastructure/model-family independence. This qualified freeze was accepted without implying publication or deployment authority. See ACKNOWLEDGEMENTS for all source credits.

A [machine-readable sanitised count extract](EVIDENCE_SUMMARY.json) reports all 37 scenario row totals and all 52 independent probe match flags. It is derived from retained results rather than publishing raw third-party artifacts; all seven mismatches remain visible in the table above.

### Release preparation check (28 December 2026)
The preparer compared every extracted kit member with the exact frozen archive and ran the pinned launcher on the extracted public candidate in a separate disposable directory: exit 0, 37/37 local scenario rows, 1,680 checks, zero failures or inconclusive, all 37 full-service statuses NOT RUN. This is a new preparer-run reproduction, not independent verification. A recursive scan of filenames and content (including nested archive) found zero matches for known confidential identifiers, private account/session URLs and private workspace paths. The scan is a targeted check, not an unconditional guarantee against any possible disclosure; only this public package is intended for public release.
