"""Repeat the five missed fault checks from the v0.5 independent review, N5.

Run python3 -I -B v05/check_sensitivity.py. These are temporary, synthetic
host copies. This measures test sensitivity only for the specified changes.
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
# Each entry specifies one source substitution, the required failing test
# and assertion, and any other test directly affected by the same change.
FAULTS = (
    ('for k in FIELDS if k != "payload"',
     'for k in FIELDS if k not in ("payload", "purpose", "units")',
     "test_purpose_and_units_bound_individually", "'COMMITTED' != 'SCOPE'",
     {"test_reduced_child_is_exact_at_execution"}),
    ('return record(db, root, "HELD")\n        db.execute("UPDATE jobs SET state=',
     'return record(db, root, "CONFIRMED")\n        db.execute("UPDATE jobs SET state=',
     "test_matching_receipt_cannot_lift_an_open_hold", "'CONFIRMED' != 'HELD'", set()),
    ('rank[reason] >= rank[old["reason"]] and fingerprint != old["fingerprint"]',
     'fingerprint != old["fingerprint"]',
     "test_weaker_observation_preserves_conflict_and_deadline",
     "[('UNKNOWN',)] != [('CONFLICT',)]", set()),
    ('effects[0][k] == job[k] for k in ("object","recipient","payload","units")',
     'effects[0][k] == job[k] for k in ("object","recipient","payload")',
     "test_different_units_after_confirmation_reopen_case", "'CONFIRMED' != 'CONFLICT'",
     {"test_material_change_reopens_acknowledgement_but_repeat_does_not"}),
    ('if (not healthy(policy) or not job or not op or op["winner"] is not None',
     'if (not job or not op or op["winner"] is not None',
     "test_renewal_requires_monitor_and_anchor", "is not None", set()),
)


def run_copy():
    """Child process. Load the unmodified correction suite from its own copy."""
    sys.path.insert(0, str(Path.cwd()))
    import test_corrections

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_corrections)
    result = unittest.TestResult()
    suite.run(result)
    if result.errors or result.skipped or result.expectedFailures or result.unexpectedSuccesses:
        raise SystemExit(f"Invalid run: {result.errors or result}")
    failures = []
    for case, trace in result.failures:
        # A unittest subtest adds parameters after its parent method name.
        name = case.id().split(" ", 1)[0].rsplit(".", 1)[-1]
        message = trace.partition("AssertionError: ")[2].split("\n", 1)[0]
        failures.append((name, message))
    print(json.dumps([result.testsRun, failures]))


def trial(source, tests):
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "host.py").write_text(source, encoding="utf-8")
        (Path(folder) / "test_corrections.py").write_bytes(tests)
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(HERE / "check_sensitivity.py"), "--run-copy"],
            cwd=folder, stdout=subprocess.PIPE, text=True, check=True, timeout=120,
        )
        return json.loads(proc.stdout)


def main():
    source = (HERE / "host.py").read_text(encoding="utf-8")
    tests = (HERE / "test_corrections.py").read_bytes()
    count, failures = trial(source, tests)
    if count == 0 or failures:
        raise SystemExit(f"Intact copy failed: {count} tests, {failures}")
    print(f"Intact copy passed all {count} tests.", flush=True)
    for original, changed, target, expected, related in FAULTS:
        if source.count(original) != 1 or original == changed:
            raise SystemExit(f"Expected exactly one edit site for {target}")
        mutated=source.replace(original, changed, 1)
        if target=="test_different_units_after_confirmation_reopen_case":
            # v0.2.1 independently checks attribution on every affected
            # destination. Original single fault must now be masked.
            ran, failures = trial(mutated, tests)
            if ran!=count or failures: raise SystemExit(f"Unexpected single-control result: {failures}")
            print("Original effect-units mutation masked by independent attribution guard.",flush=True)
            second=" OR e.units IS NOT j.units"
            if mutated.count(second)!=1: raise SystemExit("Missing compound edit site")
            mutated=mutated.replace(second,"",1)
        ran, failures = trial(mutated, tests)
        observed = next((msg for name, msg in failures if name == target and expected in msg), None)
        unrelated = {name for name, _ in failures} - related - {target}
        if ran != count or unrelated or not observed:
            raise SystemExit(f"Unexpected result for {target}: {ran} tests, {failures}")
        print(f"Detected by {target}: {observed}", flush=True)
    print(f"Detected all {len(FAULTS)} changes in separate runs of {count} tests with no errors.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--run-copy"]:
        run_copy()
    else:
        main()
