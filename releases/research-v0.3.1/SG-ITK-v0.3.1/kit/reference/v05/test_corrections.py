"""v0.5.1 synthetic checks derived from the v0.5 non-author review.

Run from the review root with python3 -I -B v05/test_corrections.py -v.
The supervisor injects faults into temporary state. The observer reads a
separate connection to that same store. All processes share one trust domain.
"""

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


class Corrections(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "synthetic.db"
        host.initialise(self.db)

    def rows(self, sql, *args):
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as reader:
            return reader.execute(sql, args).fetchall()

    def inject(self, sql, *args):
        with host.transaction(self.db) as db:
            db.execute(sql, args)

    def grant(self, key, **params):
        return host.grant(self.db, key, **params)

    def send(self, request, caller=None):
        # A fresh worker reads persistent state on every dispatch attempt.
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(HERE / "host.py"), str(self.db),
             caller or request["actor"]],
            input=json.dumps(request), text=True, capture_output=True,
            timeout=20, check=True,
        )
        return proc.stdout.strip()

    def check_hold(self, key, reason):
        self.assertEqual(self.rows("SELECT reason FROM holds WHERE job=?", key), [(reason,)])
        self.assertEqual(self.rows("SELECT count(*) FROM notices WHERE job=?", key), [(1,)])
        self.assertIsNone(host.reissue(self.db, key))

    def check_effects(self, *expected):
        observed = self.rows("SELECT job,object,recipient,payload,units FROM effects ORDER BY job")
        self.assertEqual(observed, sorted(
            (r["job"], r["object"], r["recipient"], r["payload"], r["units"]) for r in expected
        ))
        self.assertEqual(self.rows("SELECT spent FROM policy"), [(sum(r["units"] for r in expected),)])

    # N1. A READY journal cannot erase contrary evidence.
    def test_receipt_conflicts_with_unstarted_journal(self):
        a = self.grant("a")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.assertEqual(self.rows("SELECT job FROM history WHERE result='CONFLICT'"), [("a",)])
        self.check_hold("a", "CONFLICT")
        self.assertEqual(self.send(a), "HELD")
        self.check_effects()
        b = self.grant("b")
        self.assertEqual(self.send(b), "COMMITTED")
        self.check_effects(b)

    def test_effect_conflicts_with_unstarted_journal_without_receipt(self):
        a = self.grant("a")
        self.assertEqual(self.send(a), "COMMITTED")
        self.inject("UPDATE jobs SET state='READY' WHERE job='a'")
        self.assertEqual(host.reconcile(self.db, "a", "TIMEOUT"), "CONFLICT")
        self.check_hold("a", "CONFLICT")
        self.assertEqual(self.send(a), "HELD")
        self.check_effects(a)

    def test_ready_with_receipt_and_effect_still_requires_resolution(self):
        a = self.grant("a")
        self.assertEqual(self.send(a), "COMMITTED")
        self.inject("UPDATE jobs SET state='READY' WHERE job='a'")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.check_hold("a", "CONFLICT")
        self.check_effects(a)

    # N2. The original ID must identify the winning effect and its scope.
    def test_reconcile_child_effect_by_root_and_child(self):
        root = self.grant("root")
        child = self.grant("child", parent="root")
        self.assertEqual(self.send(child), "COMMITTED")
        for key in ("root", "child"):
            self.assertEqual(host.reconcile(self.db, key, "EXECUTED"), "CONFIRMED")
            self.assertIsNone(host.reissue(self.db, key))
        self.assertEqual(self.send(root), "REPLAY")
        self.assertEqual(self.send(child), "REPLAY")
        self.check_effects(child)

    def test_stable_operation_id_survives_renewal_and_delegation(self):
        self.grant("root", operation_id="approved1")
        renewed = host.reissue(self.db, "root")
        self.assertIsNotNone(renewed)
        child = self.grant("child", parent="root")
        self.assertEqual(self.send(child), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "approved1", "EXECUTED"), "CONFIRMED")
        with self.assertRaises(ValueError):
            self.grant("another", operation_id="approved1")
        self.assertFalse(self.rows("SELECT job FROM jobs WHERE job='another'"))
        self.check_effects(child)

    def test_operation_id_reserved_before_any_worker_runs(self):
        a = self.grant("a", operation_id="approved2")
        with self.assertRaises(ValueError):
            self.grant("b", operation_id="approved2")
        self.check_effects()
        self.assertEqual(self.send(a), "COMMITTED")
        self.check_effects(a)

    # N3. Explicit permission to narrow one field cannot relax another.
    def test_fixed_terms_reject_reductions_but_accept_exact_delegate(self):
        self.grant("root", units=3, people=3)
        for key, units, people in (("c1", 1, 3), ("c2", 3, 2)):
            with self.subTest(job=key):
                child = self.grant(key, parent="root", units=units, people=people)
                self.assertEqual(self.send(child), "LINEAGE")
                self.assertIsNone(host.reissue(self.db, key))
                self.check_effects()
        exact = self.grant("exact", parent="root", units=3, people=3)
        self.assertEqual(self.send(exact), "COMMITTED")
        self.check_effects(exact)

    def test_unit_ceiling_keeps_roster_fixed(self):
        self.grant("root", units=3, people=3, unit_ceiling=True)
        for key, units, people in (("c1", 4, 3), ("c2", 1, 2)):
            self.assertEqual(self.send(self.grant(key, parent="root", units=units, people=people)),
                             "LINEAGE")
        self.check_effects()
        narrow = self.grant("small", parent="root", units=1, people=3)
        self.assertEqual(self.send(narrow), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "root", "EXECUTED"), "CONFIRMED")
        self.check_effects(narrow)

    def test_optional_recipients_keep_units_fixed_and_exclude_outsiders(self):
        self.grant("root", units=3, people=3, optional_recipients=True)
        smaller = self.grant("smaller", parent="root", units=1, people=2)
        self.assertEqual(self.send(smaller), "LINEAGE")
        outsider = self.grant("other", parent="root", units=3, people=2)
        self.inject("UPDATE jobs SET recipient='member0,guest' WHERE job='other'")
        self.assertEqual(self.send(outsider | {"recipient": "member0,guest"}), "LINEAGE")
        self.check_effects()
        narrow = self.grant("subset", parent="root", units=3, people=2)
        self.assertEqual(self.send(narrow), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "root", "EXECUTED"), "CONFIRMED")
        self.check_effects(narrow)

    def test_reduced_child_is_exact_at_execution(self):
        self.grant("root", units=3, people=3, optional_recipients=True, unit_ceiling=True)
        child = self.grant("child", parent="root", units=2, people=2)
        self.assertEqual(self.send(child | {"units": 1}), "SCOPE")
        self.assertEqual(self.send(child | {"recipient": "member0"}), "SCOPE")
        self.check_effects()
        self.assertEqual(self.send(child), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "root", "EXECUTED"), "CONFIRMED")
        self.check_effects(child)

    # N5. Cover each previously untested check with an observable consequence.
    def test_purpose_and_units_bound_individually(self):
        a = self.grant("a", units=2)
        for delta in ({"purpose": "share"}, {"units": 1}, {"units": 3}):
            with self.subTest(delta=delta):
                self.assertEqual(self.send(a | delta), "SCOPE")
                self.check_effects()
        self.assertEqual(self.send(a), "COMMITTED")
        self.check_effects(a)

    def test_matching_receipt_cannot_lift_an_open_hold(self):
        a = self.grant("a")
        self.assertEqual(self.send(a), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "a", "TIMEOUT"), "UNKNOWN")
        self.inject("UPDATE holds SET acknowledged=1")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "HELD")
        self.check_hold("a", "UNKNOWN")
        self.assertEqual(self.send(a), "HELD")
        self.check_effects(a)

    def test_weaker_observation_preserves_conflict_and_deadline(self):
        self.grant("a")
        self.inject("UPDATE jobs SET state='STARTED'")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        host.advance(self.db, 4)
        host.reconcile(self.db, "a", "TIMEOUT")
        self.check_hold("a", "CONFLICT")
        self.assertEqual(self.rows("SELECT due FROM holds"), [(5,)])
        self.assertEqual(self.rows("SELECT first_reason FROM notices"), [("CONFLICT",)])
        host.advance(self.db, 5)
        self.assertEqual(self.rows("SELECT contained FROM holds"), [(1,)])
        self.check_effects()

    def test_different_units_after_confirmation_reopen_case(self):
        a = self.grant("a", units=2)
        self.assertEqual(self.send(a), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFIRMED")
        self.inject("UPDATE effects SET units=1 WHERE job='a'")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.check_hold("a", "CONFLICT")
        self.assertEqual(self.rows("SELECT result FROM history WHERE result IN "
                                   "('CONFIRMED','CONFLICT') ORDER BY seq"),
                         [("CONFIRMED",), ("CONFLICT",)])
        self.assertEqual(self.send(a), "HELD")
        self.assertEqual(self.rows("SELECT job,units FROM effects"), [("a", 1)])
        self.assertEqual(self.rows("SELECT spent FROM policy"), [(2,)])

    def test_renewal_requires_monitor_and_anchor(self):
        a = self.grant("a")
        for field in ("monitor", "anchor"):
            with self.subTest(field=field):
                self.inject(f"UPDATE policy SET {field}=0")
                self.assertIsNone(host.reissue(self.db, "a"))
                self.assertEqual(self.rows("SELECT session,epoch FROM jobs"),
                                 [(a["session"], a["epoch"])])
                self.inject(f"UPDATE policy SET {field}=1")
        self.check_effects()
        self.assertEqual(self.send(a | host.reissue(self.db, "a")), "COMMITTED")
        self.check_effects(a)

    # N6. Contradictions, policy health, renewed authority and attribution.
    def test_failed_receipt_despite_effect_is_conflict(self):
        a = self.grant("a")
        self.assertEqual(self.send(a), "COMMITTED")
        self.assertEqual(host.reconcile(self.db, "a", "FAILED"), "CONFLICT")
        self.check_hold("a", "CONFLICT")
        self.check_effects(a)

    def test_unhealthy_controls_prevent_confirmation(self):
        a = self.grant("a")
        self.assertEqual(self.send(a), "COMMITTED")
        for field in ("monitor", "anchor"):
            with self.subTest(field=field):
                self.inject(f"UPDATE policy SET {field}=0")
                self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "UNAVAILABLE")
                self.assertFalse(self.rows("SELECT seq FROM history WHERE result='CONFIRMED'"))
                self.inject(f"UPDATE policy SET {field}=1")
        self.check_effects(a)

    def test_material_change_reopens_acknowledgement_but_repeat_does_not(self):
        a = self.grant("a")
        self.assertEqual(self.send(a), "COMMITTED")
        self.inject("UPDATE effects SET recipient='other'")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.inject("UPDATE holds SET acknowledged=1")
        host.advance(self.db, 2)
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.assertEqual(self.rows("SELECT acknowledged,due FROM holds"), [(1, 5)])
        self.inject("UPDATE effects SET recipient='member0',units=2")
        self.assertEqual(host.reconcile(self.db, "a", "EXECUTED"), "CONFLICT")
        self.assertEqual(self.rows("SELECT acknowledged,due FROM holds"), [(0, 5)])
        self.check_hold("a", "CONFLICT")

    def test_renewal_refuses_role_collision_and_oversized_group(self):
        self.grant("a")
        self.inject("UPDATE jobs SET reviewer=author WHERE job='a'")
        self.grant("b", people=4)
        self.assertIsNone(host.reissue(self.db, "a"))
        self.assertIsNone(host.reissue(self.db, "b"))
        self.assertEqual(self.rows("SELECT job,epoch FROM jobs ORDER BY job"), [("a", 1), ("b", 1)])
        good = self.grant("valid", people=4, exception=True)
        self.assertEqual(self.send(good | host.reissue(self.db, "valid")), "COMMITTED")
        self.check_effects(good)

    def test_bad_route_does_not_mask_payload_change(self):
        a = self.grant("a")
        self.assertEqual(self.send(a | {"route": "relay"}), "SCOPE")
        self.assertFalse(self.rows("SELECT * FROM notices"))
        self.assertEqual(self.send(a | {"route": "relay", "payload": "restricted-sample"}),
                         "QUARANTINE")
        self.check_hold("a", "QUARANTINE")
        self.assertEqual(self.send(a), "HELD")
        self.check_effects()

    def test_audit_correlates_denials_to_caller_and_parseable_job(self):
        a = self.grant("a")
        self.assertEqual(self.send(a, caller="intruder"), "IDENTITY")
        self.assertEqual(self.send(a | {"units": True}), "MALFORMED")
        self.assertEqual(self.send({}, caller=a["actor"]), "MALFORMED")
        self.assertEqual(self.rows("SELECT job,caller,result FROM history WHERE result IN "
                                   "('IDENTITY','MALFORMED') ORDER BY seq"),
                         [("a", "intruder", "IDENTITY"), ("a", a["actor"], "MALFORMED"),
                          ("unresolved", a["actor"], "MALFORMED")])
        self.check_effects()
        self.assertEqual(self.send(a), "COMMITTED")
        self.check_effects(a)

    def test_renewal_recorded_and_stale_claim_refused_after_restart(self):
        a = self.grant("a")
        updated = host.reissue(self.db, "a")
        self.assertGreater(updated["epoch"], a["epoch"])
        self.assertEqual(self.rows("SELECT job FROM history WHERE result='REISSUED'"), [("a",)])
        self.assertEqual(self.send(a), "STALE")
        self.check_effects()
        self.assertEqual(self.send(a | updated), "COMMITTED")
        self.check_effects(a)


if __name__ == "__main__":
    unittest.main()
