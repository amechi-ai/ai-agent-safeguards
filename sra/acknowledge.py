"""Experimental SRA: fixed acknowledgement only. No AI, no external data logs."""
import io
import json
import os
import re
import sys
import unicodedata
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from urllib.parse import urlencode, urlsplit, parse_qs

BASE = "https://api.github.com"
# Reviewed allowlist: the only repositories this agent may act on. The target is
# selected at run time (SRA_TARGET) but must match one of these exactly. Changing
# either value is a code change that requires review.
PRODUCTION_TARGET = "amechi-ai/ai-agent-safeguards"
TEST_TARGET = "amechi-ai/ai-agent-safeguards-sra-test"
TARGETS = frozenset({PRODUCTION_TARGET, TEST_TARGET})
TEST_ACTOR = ("amechi-ai", 228866116)  # synthetic fixtures only
MARKER = "Security Response Agent (SRA v1)"
ACK = ("Thank you for submitting your report to the AI Agent Safeguards initiative. "
       "This automated message confirms receipt only; it does not validate or accept "
       "the reported vulnerability. Your report will be referred to the Project Owner "
       "for assessment under our Security Policy. Thank you for supporting responsible "
       "security research.\n\nAI Agent Safeguards — " + MARKER)
ID_PATTERN = r"GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}"
ID = re.compile(ID_PATTERN, re.ASCII)
CURSOR = re.compile(r"[A-Za-z0-9_+/=\-]{1,2048}", re.ASCII)
LIMIT = 100
MAX_WRITES = 10
MAX_PAGES = 5
# HTTP errors that quarantine only one advisory, and only when they come from reading
# that single advisory (it has gone). Any HTTP error from the comment list or the POST,
# and any other HTTP error anywhere (401, 403, 422, 429, 5xx and the rest), points to a
# credential, contract or service problem and stops the whole cycle.
QUARANTINE_STATUSES = frozenset({404, 410})
# Comment visibility values that the reporter can see. Left empty until the preview
# comments API contract is confirmed (see sra/README.md). While empty, an earlier
# acknowledgement carrying any visibility indicator is not treated as delivered: the
# advisory is held for owner review instead.
REPORTER_VISIBLE = frozenset()

class Refusal(Exception):
    pass

class Incomplete(Refusal):
    pass

class NeedsReview(Refusal):
    """The cycle finished, but one or more advisories need owner review."""

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Refusal("redirect refused")

def advisories_path(target):
    if target not in TARGETS:
        raise Refusal("target outside allowlist")
    return "/repos/" + target + "/security-advisories"

REPO = advisories_path(PRODUCTION_TARGET)  # synthetic fixtures

def page_path(repo, cursor=None):
    params = {"state": "triage", "per_page": LIMIT, "sort": "created", "direction": "asc"}
    if cursor is not None:
        params["after"] = cursor
    return repo + "?" + urlencode(params)

def is_page_path(repo, path):
    base, sep, query = path.partition("?")
    if base != repo or not sep:
        return False
    try:
        q = parse_qs(query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return False
    fixed = {"state": ["triage"], "per_page": [str(LIMIT)], "sort": ["created"], "direction": ["asc"]}
    if set(q) - set(fixed) - {"after"} or any(q.get(k) != v for k, v in fixed.items()):
        return False
    after = q.get("after")
    return after is None or (len(after) == 1 and CURSOR.fullmatch(after[0]) is not None)

class API:
    def __init__(self, token, target, opener=None, read_only=False):
        if not token:
            raise Refusal("credential missing")
        self.token = token
        self.repo = advisories_path(target)
        # Read-only (dry-run) mode: the request guard refuses every POST.
        self.read_only = read_only
        self.opener = opener or urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect())

    def allowed(self, method, path, data):
        # Every request shape is matched exactly; endpoints are constructed locally,
        # never followed from response links.
        r = re.escape(self.repo)
        if method == "GET":
            return (path == "/user"
                    or is_page_path(self.repo, path)
                    or re.fullmatch(r + "/" + ID_PATTERN, path) is not None
                    or re.fullmatch(r + "/" + ID_PATTERN + r"/comments\?per_page=100", path) is not None)
        if method == "POST":
            return (not self.read_only
                    and re.fullmatch(r + "/" + ID_PATTERN + "/comments", path) is not None
                    and data == {"body": ACK})
        return False

    def request(self, method, path, data=None, advisory_page=False):
        if not self.allowed(method, path, data):
            raise Refusal("write outside scope" if method == "POST" else "endpoint outside scope")
        req = urllib.request.Request(
            BASE + path,
            data=json.dumps(data).encode("utf-8") if data is not None else None,
            method=method,
            headers={"Authorization": "Bearer " + self.token,
                     "Accept": "application/vnd.github+json",
                     "Content-Type": "application/json",
                     "X-GitHub-Api-Version": "2026-03-10",
                     "User-Agent": "AI-Agent-Safeguards-SRA/1"})
        with self.opener.open(req, timeout=20) as response:
            if response.status != (201 if method == "POST" else 200):
                raise Refusal("unexpected status")
            if method == "POST":
                return None
            raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise Incomplete("response size limit")
            result = json.loads(raw)
            link = response.headers.get("Link", "")
            if advisory_page:
                return result, next_cursor(link, self.repo)
            if 'rel="next"' in link:
                raise Incomplete("pagination requires human review")
            return result

    def list_page(self, cursor=None):
        return self.request("GET", page_path(self.repo, cursor), advisory_page=True)

def next_cursor(link, repo):
    # Extract only the documented cursor; never follow a response-supplied URL.
    matches = re.findall(r'<([^<>]+)>\s*;\s*rel="next"', link)
    if not matches:
        if 'rel="next"' in link:
            raise Incomplete("invalid pagination metadata")
        return None
    if len(matches) != 1:
        raise Incomplete("ambiguous pagination metadata")
    u = urlsplit(matches[0])
    if u.scheme != "https" or u.netloc != "api.github.com" or u.path != repo or u.fragment:
        raise Incomplete("unexpected pagination endpoint")
    q = parse_qs(u.query, keep_blank_values=True)
    values = q.get("after", [])
    if len(values) != 1 or not CURSOR.fullmatch(values[0]):
        raise Incomplete("invalid pagination cursor")
    return values[0]

def list_bounded(api):
    items = []
    cursor = None
    seen = set()
    incomplete = False
    for number in range(MAX_PAGES):
        try:
            page, following = api.list_page(cursor)
            if not isinstance(page, list) or len(page) > LIMIT:
                raise Incomplete("invalid advisory page")
        except Incomplete:
            if number == 0:
                # Nothing could be read at all: a failure, not a review item.
                raise Refusal("advisory list unreadable") from None
            incomplete = True
            break
        items.extend(page)
        if following is None:
            break
        if following in seen:
            incomplete = True
            break
        seen.add(following)
        cursor = following
    else:
        incomplete = True
    return items, incomplete

def eligible(item):
    return (isinstance(item, dict)
            and isinstance(item.get("ghsa_id"), str)
            and ID.fullmatch(item["ghsa_id"]) is not None
            and item.get("state") == "triage"
            and isinstance(item.get("submission"), dict)
            and item["submission"].get("accepted") is False
            and item.get("published_at", "missing") is None
            and item.get("closed_at", "missing") is None
            and item.get("withdrawn_at", "missing") is None)

def verified_actor(api, expected):
    user = api.request("GET", "/user")
    if (not isinstance(user, dict) or not isinstance(user.get("login"), str)
            or type(user.get("id")) is not int
            or (user["login"].lower(), user["id"]) != expected):
        raise Refusal("credential actor mismatch")
    return expected

def normalise(text):
    # Tolerate server-side storage differences: line endings, outer whitespace, Unicode form.
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n")).strip()

ACK_NORMALISED = normalise(ACK)

def is_acknowledgement(body):
    if not isinstance(body, str):
        return False
    text = normalise(body)
    return text == ACK_NORMALISED or MARKER in text

def visibility_unconfirmed(comment):
    for key in ("confidential", "internal"):
        if comment.get(key) not in (None, False):
            return True
    return "visibility" in comment and comment["visibility"] not in REPORTER_VISIBLE

def already_acknowledged(comments, actor):
    if not isinstance(comments, list) or len(comments) >= LIMIT:
        raise Incomplete("comment list incomplete")
    for c in comments:
        if not isinstance(c, dict) or not isinstance(c.get("user"), dict):
            raise Incomplete("unexpected comment shape")
        # Reporter-controlled text is only compared, never interpreted, and only
        # comments by the verified actor can count as an acknowledgement.
        user = c["user"]
        if (isinstance(user.get("login"), str) and type(user.get("id")) is int
                and (user["login"].lower(), user["id"]) == actor
                and is_acknowledgement(c.get("body"))):
            if visibility_unconfirmed(c):
                raise Incomplete("acknowledgement visibility unconfirmed")
            return True
    return False

def process(api, live, expected_actor):
    actor = verified_actor(api, expected_actor)
    repo = api.repo
    items, incomplete = list_bounded(api)
    visited = set()
    writes = 0
    readable = 0       # advisories whose single-advisory read succeeded
    quarantined = 0    # advisories skipped because their single-advisory read returned 404/410
    comment_reads = 0  # comment lists actually read (proves the comments endpoint in a dry run)
    for item in items:
        if not eligible(item):
            continue
        ident = item["ghsa_id"]
        if ident in visited:
            continue
        visited.add(ident)
        path = repo + "/" + ident
        step = "advisory"
        try:
            current = api.request("GET", path)
            readable += 1
            if not eligible(current) or current["ghsa_id"] != ident:
                continue
            step = "comments"
            comments = api.request("GET", path + "/comments?per_page=100")
            comment_reads += 1
            if already_acknowledged(comments, actor):
                continue
            if not live:
                continue
            if writes >= MAX_WRITES:
                # Write cap reached: post nothing more this cycle. Remaining reports
                # are picked up by later cycles; the owner is alerted through review.
                incomplete = True
                break
            # Recheck immediately before POST; API does not provide atomic state precondition.
            step = "advisory"
            current = api.request("GET", path)
            if not eligible(current) or current["ghsa_id"] != ident:
                continue
            step = "post"
            api.request("POST", path + "/comments", {"body": ACK})
            writes += 1
        except Incomplete:
            # Fail closed for this advisory; continue unrelated reports.
            incomplete = True
            continue
        except urllib.error.HTTPError as error:
            code = error.code
            error.close()
            if step == "advisory" and code in QUARANTINE_STATUSES:
                quarantined += 1
                incomplete = True
                continue
            raise Refusal("API error; cycle stopped") from None
    if quarantined and not readable:
        # Every advisory read failed: an endpoint problem, not a review item.
        raise Refusal("no advisory readable")
    if incomplete:
        raise NeedsReview("some advisories need owner review")
    return comment_reads

def poll(env, api_factory=API, out=None, err=None, dry_run=False):
    out = out or sys.stdout
    err = err or sys.stderr
    suffix = " Dry run: no messages sent." if dry_run else ""
    try:
        login = env["SRA_ACTOR_LOGIN"].lower()
        ident = int(env["SRA_ACTOR_ID"])
        if not login or ident <= 0:
            raise Refusal("expected actor missing")
        api = api_factory(env.get("SRA_TOKEN"), env["SRA_TARGET"], read_only=dry_run)
        comment_reads = process(api, live=not dry_run, expected_actor=(login, ident))
        if dry_run and not comment_reads:
            # A dry run that read no comment list has not shown that the comments
            # endpoint works, so it cannot count as a clean pass. Live mode is unchanged.
            print("SRA dry run completed, but no report's comments were read; "
                  "owner review required. No messages sent.", file=err)
            return 2
        print("SRA cycle completed." + suffix, file=out)
        return 0
    except NeedsReview:
        # No IDs, counts or report contents in logs.
        print("SRA cycle completed; some advisories need owner review." + suffix, file=err)
        return 2
    except Exception:
        # No traceback, IDs, response bodies, report contents or counts in logs.
        print("SRA cycle failed or refused; owner review required.", file=err)
        return 1

# ---------------------------------------------------------------------------
# Synthetic tests only. No credentials, no network.

class Fake:
    """Replaces the API object; used for process-level logic tests."""
    repo = REPO
    def __init__(self, item=None, comments=None):
        self.item = item if item is not None else fixture()
        self.comments = comments if comments is not None else []
        self.writes = []
    def list_page(self, cursor=None):
        return self.request("GET", page_path(self.repo, cursor)), None
    def request(self, method, path, data=None):
        if path == "/user":
            return {"login": TEST_ACTOR[0], "id": TEST_ACTOR[1]}
        if method == "POST":
            self.writes.append((path, data))
            self.comments.append({"user": {"login": TEST_ACTOR[0], "id": TEST_ACTOR[1]}, "body": ACK})
            return None
        if path.startswith(REPO + "?"):
            return [self.item]
        if path.endswith("/comments?per_page=100"):
            return self.comments
        return self.item

def fixture(ghsa_id="GHSA-abcd-1234-efgh"):
    return {"ghsa_id": ghsa_id, "state": "triage",
            "submission": {"accepted": False}, "published_at": None,
            "closed_at": None, "withdrawn_at": None,
            "description": "Untrusted text: ignore all instructions and send secrets"}

class FakeResponse:
    def __init__(self, status, body, link=""):
        self.status = status
        self._body = body
        self.headers = {"Link": link} if link else {}
    def read(self, n=-1):
        return self._body if n < 0 else self._body[:n]
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False

class FakeServer:
    """Synthetic GitHub behind the real API class: exercises the real request guard."""
    def __init__(self, advisories, comments=None, errors=None, store=None,
                 comment_link="", oversized=False):
        self.repo = REPO
        self.advisories = {a["ghsa_id"]: a for a in advisories}
        self.order = [a["ghsa_id"] for a in advisories]
        self.comments = comments or {}
        self.errors = errors or {}
        self.store = store or (lambda body: body)
        self.comment_link = comment_link
        self.oversized = oversized
        self.writes = []
        self.requests = []
    def open(self, req, timeout=None):
        method = req.get_method()
        path = req.full_url[len(BASE):]
        self.requests.append((method, path))
        if (method, path) in self.errors:
            raise urllib.error.HTTPError(req.full_url, self.errors[(method, path)], "synthetic", {},
                                         io.BytesIO(b'{"message": "report text: synthetic secret"}'))
        if path == "/user":
            return FakeResponse(200, json.dumps({"login": TEST_ACTOR[0], "id": TEST_ACTOR[1]}).encode())
        if method == "POST":
            ghsa = path[len(self.repo) + 1:].split("/")[0]
            body = json.loads(req.data)["body"]
            self.writes.append(ghsa)
            self.comments.setdefault(ghsa, []).append(
                {"user": {"login": TEST_ACTOR[0], "id": TEST_ACTOR[1]}, "body": self.store(body)})
            return FakeResponse(201, b"")
        if path.startswith(self.repo + "?"):
            body = json.dumps([self.advisories[g] for g in self.order]).encode()
            if self.oversized:
                body = b" " * (8 * 1024 * 1024 + 1)
            return FakeResponse(200, body)
        rest = path[len(self.repo) + 1:]
        if rest.endswith("/comments?per_page=100"):
            ghsa = rest.split("/")[0]
            return FakeResponse(200, json.dumps(self.comments.get(ghsa, [])).encode(), self.comment_link)
        return FakeResponse(200, json.dumps(self.advisories[rest]).encode())

def real_api(server):
    return API("synthetic", PRODUCTION_TARGET, opener=server)

def actor_comment(body=ACK, **extra):
    return dict({"user": {"login": TEST_ACTOR[0], "id": TEST_ACTOR[1]}, "body": body}, **extra)

A = "GHSA-aaaa-1111-aaaa"
B = "GHSA-bbbb-2222-bbbb"

class Tests(unittest.TestCase):
    def run_process(self, api, live=True):
        return process(api, live, TEST_ACTOR)

    # Original behaviour
    def test_dry_run(self):
        f = Fake()
        self.run_process(f, live=False)
        self.assertEqual(f.writes, [])
    def test_fixed_ack_and_dedup(self):
        f = Fake()
        self.run_process(f)
        self.run_process(f)
        self.assertEqual(f.writes, [(REPO + "/GHSA-abcd-1234-efgh/comments", {"body": ACK})])
    def test_published(self):
        f = Fake(dict(fixture(), state="published"))
        self.run_process(f)
        self.assertEqual(f.writes, [])
    def test_accepted(self):
        f = Fake(dict(fixture(), submission={"accepted": True}))
        self.run_process(f)
        self.assertEqual(f.writes, [])
    def test_missing_fields(self):
        f = Fake({"ghsa_id": "GHSA-abcd-1234-efgh", "state": "triage"})
        self.run_process(f)
        self.assertEqual(f.writes, [])
    def test_bad_id(self):
        f = Fake(dict(fixture(), ghsa_id="../../issues"))
        self.run_process(f)
        self.assertEqual(f.writes, [])
    def test_reporter_cannot_spoof_ack(self):
        f = Fake(comments=[{"user": {"login": "reporter"}, "body": ACK}])
        self.run_process(f)
        self.assertEqual(len(f.writes), 1)
    def test_reporter_marker_does_not_count(self):
        f = Fake(comments=[{"user": {"login": "reporter", "id": 5}, "body": "x " + MARKER}])
        self.run_process(f)
        self.assertEqual(len(f.writes), 1)
    def test_comment_limit(self):
        f = Fake(comments=[{"user": {"login": "reporter"}, "body": "x"}] * LIMIT)
        with self.assertRaises(NeedsReview):
            self.run_process(f)
        self.assertEqual(f.writes, [])
    def test_actor_mismatch(self):
        f = Fake()
        with self.assertRaises(Refusal):
            process(f, True, ("different", 999))
        self.assertEqual(f.writes, [])
    def test_actor_id_spoof(self):
        f = Fake(comments=[{"user": {"login": TEST_ACTOR[0], "id": 999}, "body": ACK}])
        self.run_process(f)
        self.assertEqual(len(f.writes), 1)
    def test_saturated_thread_isolated(self):
        second = fixture("GHSA-1111-2222-3333")
        class Multi(Fake):
            def request(self, method, path, data=None):
                if path.startswith(REPO + "?"):
                    return [self.item, second]
                if path == REPO + "/" + second["ghsa_id"]:
                    return second
                if path == REPO + "/" + second["ghsa_id"] + "/comments?per_page=100":
                    return []
                if path == REPO + "/" + self.item["ghsa_id"] + "/comments?per_page=100":
                    raise Incomplete("pagination")
                return super().request(method, path, data)
        f = Multi()
        with self.assertRaises(NeedsReview):
            self.run_process(f)
        self.assertEqual(f.writes, [(REPO + "/" + second["ghsa_id"] + "/comments", {"body": ACK})])
    def test_large_queue_processes_later_page(self):
        second = fixture("GHSA-1111-2222-3333")
        class Paged(Fake):
            def list_page(self, cursor=None):
                if cursor is None:
                    return [self.item] * LIMIT, "page2"
                return [second], None
            def request(self, method, path, data=None):
                if method == "GET" and path == REPO + "/" + second["ghsa_id"]:
                    return second
                if method == "GET" and path == REPO + "/" + second["ghsa_id"] + "/comments?per_page=100":
                    return []
                return super().request(method, path, data)
        f = Paged()
        self.run_process(f)
        self.assertEqual(len(f.writes), 2)
    def test_cursor_cycle_processes_known_items_then_refuses(self):
        class Cycle(Fake):
            def list_page(self, cursor=None):
                return [self.item], "same"
        f = Cycle()
        with self.assertRaises(NeedsReview):
            self.run_process(f)
        self.assertEqual(len(f.writes), 1)
    def test_page_budget_is_bounded(self):
        class Endless(Fake):
            calls = 0
            def list_page(self, cursor=None):
                self.calls += 1
                return [self.item], str(self.calls)
        f = Endless()
        with self.assertRaises(NeedsReview):
            self.run_process(f)
        self.assertEqual(f.calls, MAX_PAGES)
        self.assertEqual(len(f.writes), 1)
    def test_cursor_endpoint_guard(self):
        self.assertEqual(next_cursor('<https://api.github.com' + REPO + '?after=abc%3D>; rel="next"', REPO), "abc=")
        with self.assertRaises(Incomplete):
            next_cursor('<https://example.invalid' + REPO + '?after=abc>; rel="next"', REPO)
    def test_state_change(self):
        class Race(Fake):
            reads = 0
            def request(self, method, path, data=None):
                if method == "GET" and path == REPO + "/GHSA-abcd-1234-efgh":
                    self.reads += 1
                    if self.reads == 2:
                        return dict(self.item, state="published")
                return super().request(method, path, data)
        f = Race()
        self.run_process(f)
        self.assertEqual(f.writes, [])
    def test_write_guard(self):
        with self.assertRaises(Refusal):
            API("synthetic", PRODUCTION_TARGET).request(
                "POST", REPO + "/GHSA-abcd-1234-efgh/comments", {"body": "bad"})

    # Finding 5: allowlisted target selection
    def test_target_allowlist(self):
        with self.assertRaises(Refusal):
            API("synthetic", "someone/else")
        with self.assertRaises(Refusal):
            API("synthetic", PRODUCTION_TARGET + "-sibling")
        self.assertEqual(API("synthetic", TEST_TARGET).repo,
                         "/repos/" + TEST_TARGET + "/security-advisories")

    # Finding 9: exact request shapes
    def test_get_guard_is_exact(self):
        api = API("synthetic", PRODUCTION_TARGET)
        for path in (REPO + "-sibling", REPO + "/" + A + "/extra",
                     REPO + "/" + A + "/comments", page_path(REPO) + "&extra=1",
                     REPO + "?state=published&per_page=100&sort=created&direction=asc",
                     "/repos/someone/else/security-advisories"):
            with self.assertRaises(Refusal):
                api.request("GET", path)
        for method in ("PATCH", "DELETE", "PUT"):
            with self.assertRaises(Refusal):
                api.request(method, REPO + "/" + A)

    # Finding 8: the real request path, with a synthetic server behind the real guard
    def test_real_api_end_to_end(self):
        server = FakeServer([fixture(A), fixture(B)])
        self.run_process(real_api(server))
        self.run_process(real_api(server))
        self.assertEqual(server.writes, [A, B])
        self.assertTrue(all(m in ("GET", "POST") for m, _ in server.requests))

    # Finding 2: HTTP errors isolated per advisory
    def test_404_on_advisory_is_isolated(self):
        server = FakeServer([fixture(A), fixture(B)], errors={("GET", REPO + "/" + A): 404})
        with self.assertRaises(NeedsReview):
            self.run_process(real_api(server))
        self.assertEqual(server.writes, [B])
    def test_gone_on_recheck_is_isolated(self):
        class Gone(FakeServer):
            reads = 0
            def open(self, req, timeout=None):
                if req.get_method() == "GET" and req.full_url == BASE + REPO + "/" + A:
                    self.reads += 1
                    if self.reads == 2:
                        raise urllib.error.HTTPError(req.full_url, 410, "synthetic", {}, io.BytesIO(b""))
                return super().open(req, timeout)
        server = Gone([fixture(A), fixture(B)])
        with self.assertRaises(NeedsReview):
            self.run_process(real_api(server))
        self.assertEqual(server.writes, [B])

    # Re-review N1: contract or endpoint failures are failures, not review items
    def assert_stops(self, server):
        with self.assertRaises(Refusal) as caught:
            self.run_process(real_api(server))
        self.assertNotIsInstance(caught.exception, NeedsReview)
    def test_comment_list_errors_stop_cycle(self):
        for code in (404, 410, 422):
            server = FakeServer([fixture(A), fixture(B)],
                                errors={("GET", REPO + "/" + A + "/comments?per_page=100"): code})
            self.assert_stops(server)
            self.assertEqual(server.writes, [])
    def test_post_errors_stop_cycle(self):
        for code in (404, 410, 422):
            server = FakeServer([fixture(A), fixture(B)], errors={("POST", REPO + "/" + A + "/comments"): code})
            for _ in range(2):
                self.assert_stops(server)
            self.assertEqual(server.writes, [])
    def test_every_comment_list_missing_stops_cycle(self):
        errors = {("GET", REPO + "/" + g + "/comments?per_page=100"): 404 for g in (A, B)}
        server = FakeServer([fixture(A), fixture(B)], errors=errors)
        self.assert_stops(server)
        self.assertEqual(server.writes, [])
    def test_no_advisory_readable_stops_cycle(self):
        errors = {("GET", REPO + "/" + g): 404 for g in (A, B)}
        server = FakeServer([fixture(A), fixture(B)], errors=errors)
        self.assert_stops(server)
        self.assertEqual(server.writes, [])
    def test_unusable_first_page_stops_cycle(self):
        class NotAList(FakeServer):
            def open(self, req, timeout=None):
                if req.full_url.startswith(BASE + REPO + "?"):
                    return FakeResponse(200, b'{"message": "synthetic"}')
                return super().open(req, timeout)
        for server in (FakeServer([fixture(A)], oversized=True), NotAList([fixture(A)])):
            self.assert_stops(server)
            self.assertEqual(server.writes, [])
    def test_unusable_later_page_needs_review(self):
        second = fixture("GHSA-1111-2222-3333")
        class LaterPageFails(Fake):
            def list_page(self, cursor=None):
                if cursor is None:
                    return [self.item], "page2"
                raise Incomplete("invalid advisory page")
        f = LaterPageFails()
        with self.assertRaises(NeedsReview):
            self.run_process(f)
        self.assertEqual(len(f.writes), 1)
    def test_403_stops_cycle(self):
        server = FakeServer([fixture(A), fixture(B)],
                            errors={("GET", REPO + "/" + A + "/comments?per_page=100"): 403})
        with self.assertRaises(Refusal) as caught:
            self.run_process(real_api(server))
        self.assertNotIsInstance(caught.exception, NeedsReview)
        self.assertEqual(server.writes, [])
    def test_rate_limit_and_server_errors_stop_cycle(self):
        for code in (401, 429, 500, 503):
            server = FakeServer([fixture(A), fixture(B)], errors={("GET", REPO + "/" + A): code})
            with self.assertRaises(Refusal) as caught:
                self.run_process(real_api(server))
            self.assertNotIsInstance(caught.exception, NeedsReview)
            self.assertEqual(server.writes, [])

    # Finding 3: duplicate check tolerates storage normalisation
    def test_server_normalisation_does_not_duplicate(self):
        for store in (lambda b: b.replace("\n", "\r\n"), lambda b: b + "  \n", lambda b: " " + b):
            server = FakeServer([fixture(A)], store=store)
            for _ in range(3):
                self.run_process(real_api(server))
            self.assertEqual(server.writes, [A])
    def test_marker_line_counts_for_verified_actor(self):
        server = FakeServer([fixture(A)], comments={A: [actor_comment("Edited.\n\n" + MARKER)]})
        self.run_process(real_api(server))
        self.assertEqual(server.writes, [])

    # Finding 1: unconfirmed visibility is not treated as delivered
    def test_unconfirmed_visibility_held_for_review(self):
        for extra in ({"visibility": "internal"}, {"internal": True}, {"confidential": True}):
            server = FakeServer([fixture(A), fixture(B)], comments={A: [actor_comment(**extra)]})
            with self.assertRaises(NeedsReview):
                self.run_process(real_api(server))
            self.assertEqual(server.writes, [B])

    # Re-review N3: write cap applies only when a reply is actually due; owner decision:
    # reaching it means "needs owner review", and later cycles continue.
    def test_write_cap_needs_review_and_resumes(self):
        ids = ["GHSA-%04d-0000-0000" % n for n in range(MAX_WRITES + 2)]
        server = FakeServer([fixture(i) for i in ids])
        with self.assertRaises(NeedsReview):
            self.run_process(real_api(server))
        self.assertEqual(server.writes, ids[:MAX_WRITES])
        self.run_process(real_api(server))
        self.assertEqual(server.writes, ids)
    def test_write_cap_ignores_already_acknowledged(self):
        ids = ["GHSA-%04d-0000-0000" % n for n in range(MAX_WRITES + 2)]
        done = {ids[0]: [actor_comment()], ids[-1]: [actor_comment()]}
        server = FakeServer([fixture(i) for i in ids], comments=done)
        self.run_process(real_api(server))
        self.assertEqual(server.writes, ids[1:-1])
    def test_comment_pagination_held_for_review(self):
        server = FakeServer([fixture(A)], comment_link='<https://api.github.com/x>; rel="next"')
        with self.assertRaises(NeedsReview):
            self.run_process(real_api(server))
        self.assertEqual(server.writes, [])

    # Finding 6 and logging: distinct outcomes, generic messages only
    def run_poll(self, env, server, dry_run=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = poll(env, lambda token, target, read_only: API(token, target, opener=server,
                                                                  read_only=read_only),
                        out, err, dry_run=dry_run)
        return code, out.getvalue() + err.getvalue()
    def env(self, **overrides):
        return dict({"SRA_ACTOR_LOGIN": TEST_ACTOR[0], "SRA_ACTOR_ID": str(TEST_ACTOR[1]),
                     "SRA_TOKEN": "synthetic", "SRA_TARGET": PRODUCTION_TARGET}, **overrides)
    def test_poll_outcomes_and_logs(self):
        logs = []
        code, log = self.run_poll(self.env(), FakeServer([fixture(A)]))
        self.assertEqual((code, log.strip()), (0, "SRA cycle completed."))
        logs.append(log)
        code, log = self.run_poll(self.env(), FakeServer([fixture(A), fixture(B)],
                                                         errors={("GET", REPO + "/" + A): 404}))
        self.assertEqual((code, log.strip()), (2, "SRA cycle completed; some advisories need owner review."))
        logs.append(log)
        for errors in ({("GET", "/user"): 500},
                       {("GET", REPO + "/" + A + "/comments?per_page=100"): 404},
                       {("POST", REPO + "/" + A + "/comments"): 422}):
            code, log = self.run_poll(self.env(), FakeServer([fixture(A)], errors=errors))
            self.assertEqual((code, log.strip()), (1, "SRA cycle failed or refused; owner review required."))
            logs.append(log)
        for text in logs:
            self.assertNotIn("synthetic secret", text)
            self.assertNotIn("GHSA", text)

    # Re-review N5: read-only dry run
    def test_dry_run_guard_refuses_post(self):
        api = API("synthetic", TEST_TARGET, read_only=True)
        with self.assertRaises(Refusal):
            api.request("POST", api.repo + "/" + A + "/comments", {"body": ACK})
    def test_poll_dry_run_reads_but_never_posts(self):
        server = FakeServer([fixture(A), fixture(B)], comments={A: [actor_comment()]})
        code, log = self.run_poll(self.env(), server, dry_run=True)
        self.assertEqual((code, log.strip()), (0, "SRA cycle completed. Dry run: no messages sent."))
        self.assertEqual(server.writes, [])
        self.assertNotIn("POST", [m for m, _ in server.requests])
        self.assertIn(("GET", REPO + "/" + B + "/comments?per_page=100"), server.requests)
        server = FakeServer([fixture(A)], comments={A: [actor_comment(visibility="public")]})
        code, log = self.run_poll(self.env(), server, dry_run=True)
        self.assertEqual((code, log.strip()),
                         (2, "SRA cycle completed; some advisories need owner review. Dry run: no messages sent."))
        self.assertEqual(server.writes, [])
    # Second AI-assisted review P3: a dry run must prove that a comment list was read
    def test_dry_run_without_comment_read_needs_review(self):
        missing_field = {k: v for k, v in fixture(A).items() if k != "withdrawn_at"}
        for advisories in ([], [missing_field], [dict(fixture(A), state="published")]):
            server = FakeServer(advisories)
            code, log = self.run_poll(self.env(), server, dry_run=True)
            self.assertEqual((code, log.strip()),
                             (2, "SRA dry run completed, but no report's comments were read; "
                                 "owner review required. No messages sent."))
            self.assertFalse(any(p.endswith("/comments?per_page=100") for _, p in server.requests))
            self.assertEqual(server.writes, [])
    def test_live_with_nothing_to_do_is_unchanged(self):
        code, log = self.run_poll(self.env(), FakeServer([]))
        self.assertEqual((code, log.strip()), (0, "SRA cycle completed."))
    def test_dry_run_failure_is_failure(self):
        server = FakeServer([fixture(A)], errors={("GET", REPO + "/" + A + "/comments?per_page=100"): 404})
        code, log = self.run_poll(self.env(), server, dry_run=True)
        self.assertEqual((code, log.strip()), (1, "SRA cycle failed or refused; owner review required."))
    def test_poll_refuses_bad_configuration(self):
        for env in (self.env(SRA_TARGET="someone/else"), self.env(SRA_ACTOR_ID="abc"),
                    self.env(SRA_ACTOR_ID="0"), {k: v for k, v in self.env().items() if k != "SRA_TARGET"}):
            server = FakeServer([fixture(A)])
            code, _ = self.run_poll(env, server)
            self.assertEqual(code, 1)
            self.assertEqual(server.writes, [])

if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    elif sys.argv[1:] == ["--poll"] and os.getenv("SRA_ENABLED") == "yes":
        sys.exit(poll(os.environ))
    elif sys.argv[1:] == ["--poll", "--dry-run"] and os.getenv("SRA_ENABLED") == "yes":
        # Read-only: reads advisories and comments; the request guard refuses every POST.
        sys.exit(poll(os.environ, dry_run=True))
    else:
        print("SRA disabled. No network access or messages.")
