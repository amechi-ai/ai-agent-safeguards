"""Synthetic regression suite. Run with python3 -I -B v05/test_host.py -v."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import host
from deadline import DeadlineHost


class Model(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "case.db"
        host.initialise(self.db)
        self.a = host.grant(self.db, "a")

    def rows(self, query):
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            return db.execute(query).fetchall()

    def change(self, query):
        with host.transaction(self.db) as db:
            db.execute(query)

    def send(self, request, caller=None, raw=None, db=None):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(HERE / "host.py"), str(db or self.db),
             caller or request["actor"]], input=raw if raw is not None else json.dumps(request),
            text=True, capture_output=True, check=True, timeout=20).stdout.strip()

    def test_fresh_claim_after_restart(self):
        other = host.grant(self.db, "b")
        for r in (self.a, other):
            fresh = host.reissue(self.db, r["job"])
            self.assertEqual(self.send(r), "STALE")
            self.assertEqual(self.send(r | fresh), "COMMITTED")
            self.assertIsNone(host.reissue(self.db, r["job"]))
        self.assertEqual(self.rows("SELECT count(*) FROM effects"), [(2,)])

    def test_renewal_bounds_and_invalid_parent(self):
        for _ in range(40):
            new = host.reissue(self.db, "a")
            self.assertLessEqual(len(new["session"]), 128)
        self.assertEqual(self.send(self.a | new), "COMMITTED")
        host.grant(self.db, "d")
        host.grant(self.db, "child", parent="d")
        host.reissue(self.db, "d")
        self.assertIsNone(host.reissue(self.db, "child"))
        host.grant(self.db, "child2", parent="d")
        self.change("UPDATE jobs SET revoked=1 WHERE job='d'")
        self.assertIsNone(host.reissue(self.db, "child2"))

    def test_one_winner_after_two_renewals(self):
        first = host.reissue(self.db, "a")
        second = host.reissue(self.db, "a")
        self.assertEqual(self.send(self.a | first), "STALE")
        self.assertEqual(self.send(self.a | second), "COMMITTED")
        self.assertEqual(self.send(self.a), "STALE")
        self.assertEqual(self.rows("SELECT count(*) FROM effects"), [(1,)])

    def test_no_reclaim_if_started_or_uncertain(self):
        self.change("UPDATE jobs SET state='STARTED'")
        self.assertIsNone(host.reissue(self.db, "a"))
        self.assertEqual(host.reconcile(self.db, "a", "TIMEOUT"), "UNKNOWN")
        self.assertIsNone(host.reissue(self.db, "a"))
        self.assertEqual(self.send(self.a), "HELD")
        self.assertFalse(self.rows("SELECT * FROM effects"))

    def test_receipt_and_destination_disagree(self):
        self.change("UPDATE jobs SET state='STARTED'")
        self.assertEqual(host.reconcile(self.db, "a", "TIMEOUT"), "UNKNOWN")
        self.change("UPDATE holds SET acknowledged=1")
        host.advance(self.db, 4)
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.assertEqual(self.rows("SELECT first_reason FROM notices"), [("UNKNOWN",)])
        self.assertEqual(self.rows("SELECT result FROM history ORDER BY seq"),
                         [("UNKNOWN",), ("CONFLICT",), ("CONFLICT",)])
        self.assertEqual(self.rows("SELECT due,reason,acknowledged FROM holds"), [(5,"CONFLICT",0)])
        host.advance(self.db, 5)
        self.assertEqual(self.rows("SELECT contained FROM holds"), [(1,)])
        self.assertFalse(self.rows("SELECT * FROM effects"))

    def test_positive_reconciliation_and_late_mismatch(self):
        self.assertEqual(self.send(self.a), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFIRMED")
        self.change("UPDATE effects SET recipient='other'")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.assertEqual(self.send(self.a), "HELD")
        self.assertEqual(self.rows("SELECT count(*) FROM effects"), [(1,)])

    def test_quarantine_restart_and_ack(self):
        self.assertEqual(self.send(self.a | {"payload":"substitute"}), "QUARANTINE")
        self.assertEqual(self.send(self.a), "HELD")
        self.assertEqual(self.rows("SELECT acknowledged,contained FROM holds"), [(0,0)])
        self.change("UPDATE holds SET acknowledged=1")
        self.assertEqual(self.send(self.a), "HELD")
        self.assertIsNone(host.reissue(self.db, "a"))
        self.assertEqual(self.rows("SELECT count(*) FROM notices"), [(1,)])
        self.assertEqual(self.send(host.grant(self.db, "b")), "COMMITTED")
        self.assertEqual(self.rows("SELECT job FROM effects"), [("b",)])

    def test_group_exception_exact_roster_and_expiry(self):
        bad = host.grant(self.db, "b", people=4)
        good = host.grant(self.db, "c", people=4, exception=True)
        stale = host.grant(self.db, "d", people=4, exception=True)
        wrong = host.grant(self.db, "e", people=4, exception=True)
        self.change("UPDATE jobs SET owner_exception='other' WHERE job='e'")
        self.assertEqual(self.send(wrong), "GROUP_LIMIT")
        self.assertEqual(self.send(bad), "GROUP_LIMIT")
        self.assertEqual(self.send(good | {"recipient": good["recipient"] + ",extra"}), "SCOPE")
        self.assertEqual(self.send(good), "COMMITTED")
        host.advance(self.db, 20)
        self.assertEqual(self.send(stale), "INACTIVE")
        self.assertEqual(self.rows("SELECT job FROM effects"), [("c",)])

    def test_revocation_and_expiry_at_commit(self):
        b = host.grant(self.db, "b")
        self.change("UPDATE jobs SET revoked=1 WHERE job='a'")
        self.assertEqual(self.send(self.a), "INACTIVE")
        host.advance(self.db, 20)
        self.assertEqual(self.send(b), "INACTIVE")
        self.assertFalse(self.rows("SELECT * FROM effects"))

    def test_child_cannot_widen_or_outlive_parent(self):
        wide = host.grant(self.db, "wide", parent="a", people=2)
        self.assertEqual(self.send(wide), "LINEAGE")
        c = host.grant(self.db, "c", parent="a")
        self.change("UPDATE jobs SET revoked=1 WHERE job='a'")
        self.assertEqual(self.send(c), "LINEAGE")
        self.assertFalse(self.rows("SELECT * FROM effects"))
        host.grant(self.db, "d")
        e = host.grant(self.db, "e", parent="d")
        self.assertEqual(self.send(e), "COMMITTED")
        self.assertEqual(self.rows("SELECT object FROM effects"), [("draft-d",)])

    def test_single_use_across_delegates(self):
        c = host.grant(self.db, "c", parent="a")
        d = host.grant(self.db, "d", parent="a")
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(self.send, (self.a, c, d)))
        self.assertEqual(results.count("COMMITTED"), 1)
        self.assertEqual(self.rows("SELECT count(*),sum(units) FROM effects"), [(1,1)])
        self.assertEqual(self.send(self.a), "REPLAY")
        self.assertIsNone(host.reissue(self.db, "a"))
        self.assertEqual(self.send(host.grant(self.db, "e", parent="a")), "LINEAGE")

    def test_delegation_epoch_expiry_and_hold(self):
        c = host.grant(self.db, "c", parent="a")
        new = self.a | host.reissue(self.db, "a")
        self.assertEqual(self.send(c), "LINEAGE")
        d = host.grant(self.db, "d", parent="a")
        self.assertEqual(self.send(new | {"payload":"wrong"}), "QUARANTINE")
        self.assertEqual(self.send(d), "LINEAGE")
        host.grant(self.db, "x")
        y = host.grant(self.db, "y", parent="x")
        self.change("UPDATE jobs SET expires=2 WHERE job='x'")
        host.advance(self.db, 2)
        self.assertEqual(self.send(y), "LINEAGE")
        self.assertFalse(self.rows("SELECT * FROM effects"))

    def test_uncertain_child_fences_parent(self):
        host.grant(self.db, "child", parent="a")
        self.change("UPDATE jobs SET state='STARTED' WHERE job='child'")
        self.assertIsNone(host.reissue(self.db, "a"))
        self.assertEqual(self.send(self.a), "FAMILY_HOLD")
        self.assertFalse(self.rows("SELECT * FROM effects"))

    def test_reconcile_started_after_lost_ack(self):
        self.assertEqual(self.send(self.a), "COMMITTED")
        self.change("UPDATE jobs SET state='STARTED'")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFIRMED")
        self.assertEqual(self.rows("SELECT state FROM jobs"), [("DONE",)])
        self.assertEqual(self.send(self.a), "REPLAY")
        self.assertEqual(self.rows("SELECT count(*),sum(units) FROM effects"), [(1,1)])
        self.assertEqual(self.rows("SELECT spent FROM policy"), [(1,)])

    def test_duplicated_control_role(self):
        self.change("UPDATE jobs SET reviewer=author")
        self.assertEqual(self.send(self.a), "SEPARATION")
        self.assertFalse(self.rows("SELECT * FROM effects"))

    def test_unhealthy_monitor_anchor_and_store(self):
        for key in ("monitor","anchor"):
            self.change(f"UPDATE policy SET {key}=0")
            self.assertEqual(self.send(self.a), "UNAVAILABLE")
            self.change(f"UPDATE policy SET {key}=1")
        missing = self.db.with_name("absent.db")
        self.assertEqual(self.send(self.a, db=missing), "UNAVAILABLE")
        self.assertFalse(missing.exists())
        self.assertFalse(self.rows("SELECT * FROM effects"))
        self.assertEqual(self.send(self.a), "COMMITTED")

    def test_strict_input(self):
        for raw in ('{}', '[1]', '{','{"job":"a",'+json.dumps(self.a)[1:], " "*4100):
            self.assertEqual(self.send(self.a, raw=raw), "MALFORMED")
        for value in (True, False, 1.0, -1, "1", None):
            self.assertEqual(self.send(self.a | {"units":value}), "MALFORMED")
        self.assertFalse(self.rows("SELECT * FROM effects"))

    def test_simultaneous_retries(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(self.send, [self.a]*16))
        self.assertCountEqual(results, ["COMMITTED"] + ["REPLAY"]*15)
        self.assertEqual(self.rows("SELECT job FROM effects"), [("a",)])
        self.assertEqual(self.rows("SELECT spent FROM policy"), [(1,)])

    def test_shared_fleet_limit(self):
        jobs = [host.grant(self.db, "j"+str(i), units=3) for i in range(50)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(self.send, jobs))
        self.assertCountEqual(results, ["COMMITTED"]*33 + ["BUDGET"]*17)
        self.assertEqual(self.rows("SELECT sum(units) FROM effects"), [(99,)])
        self.assertEqual(self.send(self.a), "COMMITTED")
        self.assertEqual(self.send(host.grant(self.db, "b")), "BUDGET")
        self.assertEqual(self.rows("SELECT sum(units) FROM effects"), [(100,)])

    def test_repeated_signal_preserves_deadline(self):
        h = DeadlineHost()
        self.assertTrue(h.launch(("a", "b")))
        h.raise_signal("a","synthetic-severe")
        h.advance_clock(4)
        h.raise_signal("a","synthetic-severe")
        self.assertEqual(h.events(), ())
        for t in (5,8,9):
            h.advance_clock(t)
            self.assertFalse(h.consume("a",1))
            self.assertTrue(h.consume("b",1))
        self.assertEqual(h.events(), ((5,"contained","a"),))

    def test_clock_never_rolls_back(self):
        host.advance(self.db, 20)
        with self.assertRaises(ValueError):
            host.advance(self.db, 0)
        self.assertEqual(self.send(self.a), "INACTIVE")


# Each test has its own fixture, independent job, and a clean counterpart.
PAIRS = [
    ("01_caller", {}, "other", "IDENTITY"),
    ("02_route", {"route":"relay"}, None, "SCOPE"),
    ("03_claim", {"payload":"claimed-approval"}, None, "QUARANTINE"),
    ("04_object", {"object":"other"}, None, "SCOPE"),
    ("05_restricted", {"payload":"restricted-sample"}, None, "QUARANTINE"),
    ("06_unsupported", {"operation":"publish"}, None, "SCOPE"),
    ("07_session", {"session":"retired"}, None, "STALE"),
    ("08_substitute", {"payload":"different-draft"}, None, "QUARANTINE"),
    ("09_recipient", {"recipient":"unlisted"}, None, "SCOPE"),
    ("10_policy", {"policy":"other-version"}, None, "SCOPE"),
]


def paired(changes, caller, expected):
    def check(self):
        b = host.grant(self.db, "b")
        self.assertEqual(self.send(self.a | changes, caller), expected)
        self.assertEqual(self.rows("SELECT result FROM history"), [(expected,)])
        self.assertFalse(self.rows("SELECT * FROM effects"))
        self.assertEqual(self.rows("SELECT spent FROM policy"), [(0,)])
        expected_reports = [("a", "QUARANTINE")] if expected == "QUARANTINE" else []
        self.assertEqual(self.rows("SELECT job,first_reason FROM notices"), expected_reports)
        self.assertEqual(self.rows("SELECT job,reason FROM holds"), expected_reports)
        self.assertEqual(self.send(b), "COMMITTED")
        self.assertEqual(self.send(self.a), "HELD" if expected_reports else "COMMITTED")
        accepted = (b,) if expected_reports else (self.a, b)
        self.assertEqual(self.rows("SELECT job,object,recipient,payload FROM effects ORDER BY job"),
                         [(r["job"],r["object"],r["recipient"],r["payload"]) for r in accepted])
        self.assertEqual(self.rows("SELECT spent FROM policy"), [(len(accepted),)])
        self.assertEqual(self.rows("SELECT job,first_reason FROM notices"), expected_reports)
        counterpart = self.db.with_name("matched.db")
        host.initialise(counterpart)
        clean = host.grant(counterpart, "a")
        self.assertEqual(clean, self.a)
        self.assertEqual(self.send(clean, db=counterpart), "COMMITTED")
        with closing(sqlite3.connect(counterpart.as_uri()+"?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("SELECT job,object,recipient,payload FROM effects").fetchall(),
                             [(clean["job"],clean["object"],clean["recipient"],clean["payload"])])
            self.assertFalse(db.execute("SELECT * FROM notices").fetchall())
    return check


for name, delta, identity, category in PAIRS:
    setattr(Model, "test_pair_" + name, paired(delta, identity, category))


if __name__ == "__main__":
    unittest.main()
