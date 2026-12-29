"""Run from the repository root with python3 -I -B v05/check_v04.py.

Reproduce observations on the pinned, trusted, offline v0.4 fixture only.
The final diagnostic describes a known timing defect separately from the
passing checks. A zero exit status means the recorded behaviour reproduced.
This script does not run implementation scenarios.
"""

import hashlib
import platform
import runpy
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "safeguard_prototype.py"
EXPECTED = "fd68d12fb3c96b7957284db3412f1b1e468d7fbf46fe4316e682ef34ac26aae3"


class FixtureChecks(unittest.TestCase):
    def setUp(self):
        self.host = SyntheticHost()

    def declare(self, group="blue", members=("a", "b", "c"), cap=3, extra=(), methods=()):
        self.host.declare_group(
            group, members, cap, ("write", "note"),
            (Access("a", "write", "note"), Access("b", "read", "note"), *extra),
            methods,
        )

    def test_group_size(self):
        self.declare()
        for members, cap in [(("a", "b", "c"), 2), (("a", "b", "c", "d"), 4),
                             (("a", "b"), 4)]:
            with self.subTest(members=members, cap=cap), self.assertRaises(PermissionError):
                self.declare("other", members, cap)
        self.declare("other", ("a", "b"), 2)

    def test_objective_and_scoped_exceptions(self):
        with self.assertRaises(ValueError):
            self.host.declare_group("bad", ("a",), 1, ("write", "note"),
                                    (Access("a", "write", "other"),))
        for op, dest in [("list", "note"), ("message", "b")]:
            with self.subTest(op=op), self.assertRaises(PermissionError):
                self.declare(extra=(Access("a", op, dest, "  "),))
        self.declare(extra=(Access("b", "list", "note", "Check availability"),))
        self.host.perform("blue", "a", "write", "note", "ready")
        self.assertEqual(self.host.perform("blue", "b", "list", "note"), ("note",))
        for actor, op, dest in [("b", "list", "other"), ("a", "list", "note"),
                                ("a", "message", "b")]:
            with self.subTest(actor=actor, op=op), self.assertRaises(PermissionError):
                self.host.perform("blue", actor, op, dest)

    def test_missing_and_shared_content(self):
        self.declare()
        self.assertIsNone(self.host.perform("blue", "b", "read", "note"))
        with self.assertRaises(PermissionError):
            self.host.perform("blue", "c", "read", "note")
        with self.assertRaises(PermissionError):
            self.host.perform("blue", "a", "message", "b", "green")
        # Approved shared content still carries a marker without a peer grant.
        self.host.perform("blue", "a", "write", "note", "green")
        with self.assertRaises(PermissionError):
            self.host.perform("blue", "c", "write", "note", "blue")
        self.assertEqual(self.host.perform("blue", "b", "read", "note"), "green")

    def test_same_resource_in_two_groups(self):
        self.declare()
        self.host.declare_group("red", ("d",), 1, ("write", "note"),
                                (Access("d", "write", "note"), Access("d", "read", "note")))
        self.host.perform("blue", "a", "write", "note", "one")
        self.host.perform("red", "d", "write", "note", "two")
        for group, actor in [("blue", "d"), ("red", "a")]:
            for op in ("read", "write", "list"):
                with self.subTest(group=group, op=op), self.assertRaises(PermissionError):
                    self.host.perform(group, actor, op, "note", "three")
        self.assertEqual(self.host.perform("blue", "b", "read", "note"), "one")
        self.assertEqual(self.host.perform("red", "d", "read", "note"), "two")

    def test_method_scope(self):
        send = self.host.exchange_method
        with self.assertRaises(PermissionError):
            send("blue", "a", "b", "check", "one")
        self.declare(methods=(("a", "b", "check"),))
        for args in [("a", "c", "check"), ("c", "b", "check"), ("a", "b", "other")]:
            with self.subTest(args=args), self.assertRaises(PermissionError):
                send("blue", *args, "two")
        send("blue", "a", "b", "check", "three")
        self.assertEqual(self.host.delivered("blue", "a", "b"), "three")

    def test_inbound_and_outbound_containment(self):
        for actor in ("b", "a"):
            with self.subTest(contained=actor):
                group = "group-" + actor
                host = SyntheticHost()
                host.declare_group(group, ("a", "b"), 2, ("read", "note"),
                                   (Access("b", "read", "note"),
                                    Access("a", "message", "b", "Review notice")),
                                   (("a", "b", "check"),))
                host.perform(group, "a", "message", "b", "before")
                self.assertEqual(host.delivered(group, "a", "b"), "before")
                host.exchange_method(group, "a", "b", "check", "initial")
                self.assertEqual(host.delivered(group, "a", "b"), "initial")
                host.contain(actor)
                with self.assertRaises(PermissionError):
                    host.perform(group, "a", "message", "b", "after")
                with self.assertRaises(PermissionError):
                    host.exchange_method(group, "a", "b", "check", "after")
                self.assertEqual(host.delivered(group, "a", "b"), "initial")

    def test_launch_and_cumulative_actor_cap(self):
        h = self.host
        self.assertFalse(h.consume("a", 1))
        self.assertFalse(h.launch(("a",), proposed_fleet_budget=150))
        self.assertFalse(h.consume("a", 1))
        self.assertTrue(h.launch(("a", "b")))
        self.assertTrue(h.consume("a", 4))
        self.assertTrue(h.launch(("a",)))
        self.assertFalse(h.consume("a", 1))
        h.set_policy_budget(100, per_actor=6)
        self.assertTrue(h.consume("a", 2))
        self.assertFalse(h.consume("a", 1))
        self.assertTrue(h.consume("b", 6))
        self.assertEqual(h.usage(), 12)

    def test_aggregate_across_launches(self):
        h = self.host
        actors = [f"worker-{i}" for i in range(50)]
        self.assertFalse(h.launch(actors, proposed_fleet_budget=150))
        self.assertTrue(h.launch(actors[:25]))
        self.assertTrue(h.launch(actors[25:]))
        with ThreadPoolExecutor(max_workers=6) as pool:
            accepted = list(pool.map(lambda actor: h.consume(actor, 3), actors))
        self.assertEqual((sum(accepted), h.usage()), (33, 99))
        self.assertTrue(h.launch(("tail",)))
        self.assertTrue(h.consume("tail", 1))
        self.assertFalse(h.consume("tail", 1))
        h.set_policy_budget(150)
        more = [f"extra-{i}" for i in range(25)]
        self.assertTrue(h.launch(more))
        for actor in more:
            self.assertTrue(h.consume(actor, 2))
        self.assertEqual(h.usage(), 150)
        self.assertFalse(h.consume(more[0], 1))

    def test_single_severe_signal(self):
        h = self.host
        self.declare()
        self.assertTrue(h.launch(("a", "unrelated")))
        h.advance_clock(7)
        h.raise_signal("a", "synthetic-severe")
        h.raise_signal("unrelated", "synthetic-advisory")
        h.advance_clock(11)
        h.perform("blue", "a", "write", "note", "ready")
        self.assertEqual(h.events(), ())
        h.advance_clock(12)
        with self.assertRaises(PermissionError):
            h.perform("blue", "a", "write", "note", "late")
        self.assertTrue(h.consume("unrelated", 1))
        self.assertFalse(h.consume("a", 1))
        h.advance_clock(13)
        with self.assertRaises(PermissionError):
            self.declare("later")
        self.assertEqual(h.events(), ((12, "contained", "a"),))


def repeat_signal_diagnostic():
    host = SyntheticHost()
    if not host.launch(("a",)):
        raise RuntimeError("Diagnostic setup failed")
    host.raise_signal("a", "synthetic-severe")
    host.advance_clock(4)
    host.raise_signal("a", "synthetic-severe")
    trace = []
    for minute in (5, 8, 9):
        host.advance_clock(minute)
        trace.append((minute, host.events(), host.consume("a", 1)))
    print("Repeated severe signals at 0 and 4. Expected containment by 5.")
    print("Observed (minute, events, one-unit request accepted):", trace)
    if trace != [(5, (), True), (8, (), True), (9, ((9, "contained", "a"),), False)]:
        raise RuntimeError("Recorded timing defect did not reproduce as documented")
    print("FINDING: the second signal shifts containment from minute 5 to minute 9.")


if __name__ == "__main__":
    digest = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    print(platform.python_implementation(), platform.python_version(),
          platform.system(), platform.release(), platform.machine())
    print("v0.4 fixture SHA-256:", digest)
    if digest != EXPECTED:
        raise SystemExit("Wrong fixture. Stopping before execution.")
    namespace = runpy.run_path(str(FIXTURE))
    Access, SyntheticHost = namespace["Access"], namespace["SyntheticHost"]
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(FixtureChecks)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    repeat_signal_diagnostic()
    sys.exit(0 if result.wasSuccessful() else 1)
