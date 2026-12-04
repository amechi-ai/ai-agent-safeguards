# Security Response Agent — staged deployment

Status: proposed; no live credential, no live report read, no live message sent. The SRA is a deterministic Python process, not an LLM. The public repository holds source and synthetic tests only. Run the live workflow from a separate restricted private repository, not from public PRs. Do not supply credentials in chat, code, issues or public workflow logs.

## GitHub API contract (to be confirmed before any integration test)

The SRA lists triage advisories and reads them through the documented repository security advisories REST API: https://docs.github.com/en/rest/security-advisories/repository-advisories?apiVersion=2026-03-10 .

Reading and posting advisory comments relies on a separate API that GitHub announced on 2 October 2026 as a **public preview**, for public repositories only: https://github.blog/changelog/2026-10-02-repository-security-advisory-comments-api-in-public-preview . Its reference is not yet part of the page above, and preview APIs can change without a version change. The code currently assumes:

| Item | Assumed by the code | Confirmed |
| --- | --- | --- |
| List comments | `GET /repos/{owner}/{repo}/security-advisories/{ghsa_id}/comments?per_page=100` | Not yet |
| Add comment | `POST` to the same path with body `{"body": ...}`, expecting `201` | Not yet |
| Headers | `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2026-03-10` | Not yet |
| Visibility | Regular comments are visible to the reporter; confidential comments are not returned by the API ([changelog](https://github.blog/changelog/2026-10-02-confidential-comments-on-repository-security-advisories)); default for API-posted comments not stated | Not yet |
| Pagination | `Link` header with `rel="next"` | Not yet |

Until this table is confirmed and recorded, `REPORTER_VISIBLE` in `acknowledge.py` stays empty. While it is empty, an earlier acknowledgement that carries any visibility indicator (`visibility`, `internal` or `confidential`) is not treated as delivered: that advisory is held for owner review instead of being assumed acknowledged or posted to again. If the confirmed contract provides a reporter-visible visibility value or requires a visibility field on posting, update `REPORTER_VISIBLE` and, if needed, the POST guard in a reviewed change.

## Behaviour

The prototype acts only on a repository in its reviewed in-code allowlist (the production repository and one disposable test repository), selected at run time through `SRA_TARGET` and refused otherwise. Every request shape is matched exactly: `GET /user`, the advisory list with fixed parameters and a validated cursor, one advisory, its comment list, and a single POST of the fixed message to that advisory's comments.

It selects only triage submissions explicitly marked not accepted and not published/closed/withdrawn; rechecks before posting; recognises an earlier acknowledgement only when it was posted by the independently configured, API-verified actor (login and immutable numeric user ID) and its body, after normalising line endings, outer whitespace and Unicode form, matches the fixed message or contains the fixed footer line `Security Response Agent (SRA v1)`; enumerates up to five pages of 100 advisories using validated cursors in oldest-created-first order; limits writes to ten per cycle; follows no response URLs or redirects.

Problems with one advisory are isolated to that advisory: an incomplete or saturated comment list, an acknowledgement of unconfirmed visibility, or an HTTP 404, 410 or 422 response. The SRA skips that advisory, continues with the others, and ends the cycle with a "needs owner review" result. Any other HTTP error (401, 403, 429, server errors), a network error, a credential mismatch or the write cap stops the cycle at once.

Exit codes: `0` completed; `2` completed, but some advisories need owner review; `1` failed or refused. Logs contain one generic line only, with no IDs, counts, report contents, response bodies or tracebacks. The workflow templates turn exit code `2` into a run warning and keep `1` as a failure, so that a backlog needing review is visible without masking hard failures.

The JSON API necessarily delivers untrusted report content to memory; the process does not interpret or execute it. No LLM, attachments, delegation, acceptance, triage changes, publication, external links, public comments, or report body retention. GitHub's advisory itself is the receipt/acknowledgement record; no public tracking store.

## Limitations

- No atomic read-and-post operation or idempotency key; duplicate replies remain possible if two runtimes operate simultaneously, a prior acknowledgement is deleted, or a race occurs. A state change after the final read cannot be excluded.
- Duplicate detection tolerates line-ending, outer-whitespace and Unicode-form differences, and matches the footer line. A comment by the verified actor that contains the footer line counts as an acknowledgement even if it was written by hand; a stored body changed in other ways would not be recognised. The integration test must check the stored body byte for byte.
- Acknowledgements are posted with the owner's own GitHub identity (the PAT belongs to `amechi-ai`) and will appear as the owner's comments. The token's "repository security advisories: write" permission is far broader than posting a comment; it would also allow editing, closing or publishing advisories and requesting CVEs. The code permits only the request shapes above, but that limit is enforced by the same runtime that holds the token. Before production activation, place a separately run proxy that allows only those request shapes in front of the token, or use a dedicated identity.
- Budget: the worst case is about 5 list pages plus 3 requests for each of 500 advisories, roughly 1,500 requests. That can exceed the 10-minute job timeout, in which case the job is stopped (failing safe). The PAT's hourly request allowance is shared with the owner's other tokens, so unrelated automation can exhaust it.
- The five-page scan cap and ten-write cap are deliberate resource bounds, not delivery guarantees; a queue beyond the scan cap can leave later reports unprocessed across cycles until the owner reduces the backlog or approves a revised budget.
- Synthetic tests cannot establish live permissions, reporter visibility or real rate limits. No separate automatic owner notification is implemented; rely on GitHub security notifications and verify they are enabled. The 10-day response target is a separate owner policy decision.

## Activation checklist (owner only, after independent review)

1. **Merge and copy.** Review and merge the source PR. Check synthetic CI and verify the checkout action pin independently. In the private runtime repository (e.g. `ai-agent-safeguards-sra-runtime`), place the exact reviewed file at `sra/acknowledge.py`, the path the templates run, and confirm its SHA-256 matches the approved commit. Protect main; restrict write access; do not enable PR-triggered jobs with secrets.
2. **Confirm the API contract.** Before any test, confirm and record the table above: paths, headers or media type, visibility values and the default for API-posted comments, and pagination. Make any resulting code change through a reviewed PR.
3. **Prepare the disposable target.** Create the public repository `amechi-ai/ai-agent-safeguards-sra-test` (the only test target the code allows; changing it is a reviewed code change) and enable private vulnerability reporting on it. The comments API preview covers public repositories only.
4. **Prepare the test runtime.** Install `sra/test-workflow.yml.example` as `.github/workflows/sra-test.yml` in the private runtime repository. Create the `sra-test` environment, limited to protected main. In that environment only, store `SRA_TEST_TOKEN`: a fine-grained PAT scoped only to the disposable repository, repository security advisories read and write, metadata read only, expiring in 7 days or less. Set `SRA_TEST_ACTOR_LOGIN` and `SRA_TEST_ACTOR_ID` as environment variables of `sra-test`, not repository-wide. Obtain the numeric ID independently (for example from an unauthenticated `GET https://api.github.com/users/<login>`) and have it checked a second time. Never send any token to the assistant. Set repository variable `SRA_TEST_ENABLED=yes` only for the test window.
5. **Run the controlled integration test.** Submit an explicitly authorised synthetic private vulnerability report to the disposable repository from a separate reporter account, with no real findings. Pass/fail gates:
   - the reporter account sees exactly one fixed reply;
   - the stored body is byte-identical to the fixed message;
   - a repeat run adds nothing;
   - a wrong actor ID is refused with no request beyond `/user`;
   - a saturated thread is held for review while other reports are still acknowledged;
   - an advisory returning an error is skipped while others proceed;
   - an edited acknowledgement behaves as documented above.
6. **Check logs and notifications.** Download the run logs and search them for GHSA IDs, report text and the token. Set a short log retention period on the private repository. Confirm the owner receives GitHub's notification for the synthetic report and for the posted comment.
7. **Stop rule and record.** Stop and revoke the test PAT on any unexpected request, duplicate or visibility mismatch. Record who ran the test, when, and each gate's result. Afterwards revoke the test PAT, remove the secret and unset `SRA_TEST_ENABLED`.
8. **Production preparation.** Address the identity and token-authority limitation above (enforcing proxy or dedicated identity). Then create the `sra-live` environment, limited to protected main, and store `SRA_TOKEN`: a short-lived fine-grained PAT restricted to `amechi-ai/ai-agent-safeguards` only, repository security advisories read and write, metadata read only; no contents, administration or other write permission. Stop if a broader grant is requested. Set `SRA_ACTOR_LOGIN` and `SRA_ACTOR_ID` from the independently verified identity. GitHub App installation tokens are deliberately unsupported in this version; a separate reviewed implementation must verify their installation actor before adoption.
9. **Enable.** After independent acceptance of the integration results and owner release, install `sra/private-workflow.yml.example` as `.github/workflows/sra.yml`, set `SRA_ENABLED=yes` and manually dispatch from main, then allow the hourly schedule. Check run health (including warnings) daily, token expiry and notification settings; disable the variable and workflow and revoke the credential to stop. Scheduled workflows can be delayed; do not claim a guaranteed response time. Only one live runtime.
10. **Keep it private.** Keep all findings and acknowledgements private. Never attach live response logs or report payloads to a public issue. The owner handles investigations, disclosure, status changes and escalation. Email remains manual until the separate channel passes integration checks.

## Masked iCloud email

Apple Hide My Email forwards to an underlying mailbox; do not grant the SRA access to a personal inbox. Apple Mail on Mac can reply using rules when open, but automated masked sender identity, recipient filtering, no quoted sensitive body, and loop prevention need verification before activation. Prefer a dedicated security mailbox with provider-supported server-side scoped auto-response, or a tested isolated mailbox integration. Do not configure a blanket personal-mail auto-reply. Confirm routing to the designated alias and test replies from unrelated external accounts, including auto-replies and duplicate messages. No email automation is deployed by this PR.
