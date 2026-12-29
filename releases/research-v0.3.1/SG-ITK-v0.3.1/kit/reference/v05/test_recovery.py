"""Recovery, accounting and immediate restriction in synthetic fixtures."""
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
from deadline import Access, DeadlineHost

CLEARANCE = dict(controller="recovery-owner", reviewer="recovery-checker", verified_unstarted=True)


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "case.db"
        host.initialise(self.db)
        self.a = host.grant(self.db, "root", operation_id="approval1", object_id="draft")
        self.d = host.grant(self.db, "child", parent="root")

    def send(self, req):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(HERE / "host.py"), str(self.db), req["actor"]],
            input=json.dumps(req), text=True, capture_output=True, check=True, timeout=20
        ).stdout.strip()

    def query(self, q):
        with host.transaction(self.db) as db:
            return [tuple(r) for r in db.execute(q)]

    def suspend(self):
        self.assertEqual(self.send(self.d | {"payload": "changed"}), "QUARANTINE")

    def ack(self):
        self.assertTrue(host.acknowledge(self.db, "approval1", responder="responder"))

    def test_hold_across_processes_then_scoped_release(self):
        self.suspend()
        self.ack()
        host.advance(self.db, 5)
        self.assertEqual(self.send(self.d), "HELD")
        self.assertEqual(self.send(self.a), "FAMILY_HOLD")
        self.assertIsNone(host.reissue(self.db, "root"))
        self.assertEqual(self.query("SELECT due,acknowledged,contained FROM holds"), [(5,1,1)])
        self.assertEqual(self.send(host.grant(self.db, "other")), "COMMITTED")
        fresh = host.recover(self.db, "approval1", **CLEARANCE)
        self.assertEqual(fresh["epoch"], 2)
        self.assertEqual(self.send(self.d), "LINEAGE")
        self.assertEqual(self.send(self.a), "STALE")
        self.assertIsNone(host.recover(self.db, "root", **CLEARANCE))
        self.assertEqual(self.send(self.a | fresh), "COMMITTED")
        self.assertEqual(self.query("SELECT job FROM effects ORDER BY job"), [("other",),("root",)])
        self.assertEqual(self.query("SELECT result FROM history WHERE result IN "
                                    "('ACKNOWLEDGED','RECOVERED','REISSUED') ORDER BY seq"),
                         [("ACKNOWLEDGED",), ("RECOVERED",), ("REISSUED",)])

    def test_recovery_requires_every_condition(self):
        self.suspend()
        self.assertFalse(host.acknowledge(self.db, "root", responder="worker-root"))
        self.assertIsNone(host.recover(self.db, "root", **CLEARANCE))
        self.ack()
        for change in ({"controller":"worker-root"}, {"reviewer":"recovery-owner"},
                       {"verified_unstarted":False}, {"verified_unstarted":1}):
            self.assertIsNone(host.recover(self.db, "root", **(CLEARANCE | change)))
        self.assertIsNone(host.recover(self.db, "child", **CLEARANCE))
        for field in ("monitor", "anchor"):
            self.query(f"UPDATE policy SET {field}=0")
            self.assertIsNone(host.recover(self.db, "root", **CLEARANCE))
            self.query(f"UPDATE policy SET {field}=1")
        host.advance(self.db, 20)
        self.assertIsNone(host.recover(self.db, "root", **CLEARANCE))
        self.assertEqual(self.query("SELECT count(*) FROM holds"), [(1,)])
        self.assertEqual(self.query("SELECT count(*) FROM effects"), [(0,)])

    def test_stronger_hold_never_released_by_quarantine_clearance(self):
        self.suspend()
        for receipt, expected in (("TIMEOUT","UNKNOWN"), ("EXECUTED","CONFLICT")):
            self.assertEqual(host.reconcile(self.db, "approval1", receipt), expected)
            self.ack()
            self.assertIsNone(host.recover(self.db, "root", **CLEARANCE))
            self.assertEqual(host.reconcile(self.db, "root", "FAILED"), "HELD")
            self.assertEqual(host.lookup(self.db, "root")["status"], expected)
            self.assertEqual(self.send(self.d), "HELD")

    def test_receipts_unknown_id_and_clean_negative_control(self):
        self.assertEqual(host.reconcile(self.db, "unknown", "EXECUTED"), "UNKNOWN_OPERATION")
        self.assertEqual(host.lookup(self.db, "unknown"), {"status":"UNKNOWN_OPERATION"})
        self.assertEqual(host.reconcile(self.db, "approval1", "FAILED"), "NO_DISPATCH")
        self.assertEqual(self.send(self.a), "COMMITTED")

    def test_lookup_reports_the_winning_actor_and_actual_effect(self):
        self.assertEqual(self.send(self.d), "COMMITTED")
        self.assertEqual(host.lookup(self.db, "root")["status"], "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "approval1", "EXECUTED"), "CONFIRMED")
        for key in ("approval1", "root", "child"):
            info = host.lookup(self.db, key)
            self.assertEqual(info["winner"], "child")
            self.assertEqual(info["status"], "LAST_CONFIRMED")
            self.assertEqual(info["effects"], [{k:self.d[k] for k in
                ("job","object","recipient","payload","units","actor")}])
        self.query("UPDATE effects SET units=2")
        self.assertEqual(host.reconcile(self.db, "root", "EXECUTED"), "CONFLICT")
        self.assertEqual(host.lookup(self.db, "child")["status"], "CONFLICT")

    def test_mandate_reuse_versus_distinct_approval_for_same_object(self):
        with self.assertRaises(ValueError):
            host.grant(self.db, "second", object_id="draft", operation_id="approval1")
        other = host.grant(self.db, "second", object_id="draft", operation_id="approval2")
        self.assertEqual(self.send(self.d), "COMMITTED")
        self.assertEqual(self.send(other), "COMMITTED")
        self.assertEqual(self.query("SELECT count(*) FROM effects WHERE object='draft'"), [(2,)])

    def test_quota_survives_claim_renewal_and_denials(self):
        for _ in range(host.LIMIT - 1):
            self.assertEqual(host.dispatch(self.db, self.a["actor"], {}), "MALFORMED")
        fresh = host.reissue(self.db, "root")
        self.assertIsNotNone(fresh)
        self.assertEqual(self.send(self.a), "STALE")
        self.assertEqual(self.send(self.a | fresh), "ATTEMPT_LIMIT")
        self.assertIsNone(host.reissue(self.db, "root"))
        self.assertEqual(self.query("SELECT total FROM attempts"), [(host.LIMIT,)])
        self.assertEqual(self.send(host.grant(self.db, "other")), "COMMITTED")

    def test_failed_local_effect_rolls_back_winner_and_spend(self):
        self.query("CREATE TRIGGER fail BEFORE INSERT ON effects BEGIN "
                   "SELECT RAISE(ABORT,'synthetic failure'); END")
        self.assertEqual(self.send(self.a), "UNAVAILABLE")
        self.assertEqual(self.query("SELECT winner,spent FROM operations,policy"), [(None,0)])
        self.assertEqual(self.query("SELECT count(*) FROM effects"), [(0,)])
        self.query("DROP TRIGGER fail")
        self.assertEqual(self.send(self.d), "COMMITTED")


class Clock(unittest.TestCase):
    def test_immediate_restriction_and_independent_deadline_observation(self):
        h = DeadlineHost()
        self.assertTrue(h.launch(("a", "b")))
        h.declare_group("g", ("a","b"), 2, ("write","x"), (
            Access("a","write","x"), Access("b","message","a","status")),
            (("a","b","x"),))
        h.raise_signal("a", "synthetic-severe")
        self.assertFalse(h.consume("a",1))
        self.assertTrue(h.consume("b",1))
        self.assertFalse(h.launch(("a",)))
        with self.assertRaises(PermissionError):
            h.perform("g","a","write","x","draft")
        with self.assertRaises(PermissionError):
            h.perform("g","b","message","a","status")
        with self.assertRaises(PermissionError):
            h.exchange_method("g","a","b","x","method")
        h.advance_clock(4)
        self.assertFalse(h.consume("a",1))
        h.raise_signal("a", "synthetic-severe")
        self.assertEqual(h.events(), ())
        h.advance_clock(5)
        h.advance_clock(11)
        self.assertEqual(h.events(), ((5,"contained","a"),))


if __name__ == "__main__":
    unittest.main()
