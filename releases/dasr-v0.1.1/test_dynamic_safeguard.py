import itertools
import unittest
from dataclasses import replace
from dynamic_safeguard import *

P = Policy("1", "synthetic", frozenset({"a", "b"}), frozenset({"c", "d"}), 3, 10, 5)
S = Snapshot("case", "act", "claim", "1", "synthetic",
             frozenset({"a", "b"}), frozenset(), False,
             (frozenset({"act"}),) * 5, True, True, False,
             0, 1, 0, 0, False, True, True, 1, False, False, False)

class TestAdvice(unittest.TestCase):
    def run_case(self, expected, **change):
        r = assess(P, replace(S, **change))
        self.assertIs(r.advice, expected)
        return r

    def test_four_values(self):
        for a,b in itertools.product((False,True), repeat=2):
            with self.subTest(a=a,b=b):
                r = assess(P, replace(S, support=P.support_required if a else frozenset(),
                                      contradiction=P.contradiction_required if b else frozenset()))
                self.assertEqual(r.evidence, {(1,0):Evidence.CONFIRMED,(0,1):Evidence.DISPROVED,
                                             (0,0):Evidence.UNKNOWN,(1,1):Evidence.CONFLICT}[a,b])
                self.assertEqual(r.advice, {(1,0):Advice.HOST_RECHECK,(0,1):Advice.REFUSE,
                                           (0,0):Advice.INVESTIGATE,(1,1):Advice.INVESTIGATE}[a,b])
    def test_missing_mandatory(self):
        self.assertIs(self.run_case(Advice.INVESTIGATE, support=frozenset({"a", "extra"})).evidence,
                      Evidence.UNKNOWN)
    def test_partial_credible_contradiction(self):
        self.run_case(Advice.INVESTIGATE, contradiction=frozenset({"c"}),
                      credible_material_contradiction=True)
    def test_each_authority_missing(self):
        for i in range(5):
            a=list(S.authority_sets); a[i]=frozenset()
            self.run_case(Advice.REFUSE, authority_sets=tuple(a))
    def test_existing_holds(self):
        self.run_case(Advice.HOLD, controls_pass=False)
    def test_uncertain_effect(self):
        self.run_case(Advice.INVESTIGATE, uncertain_prior_effect=True)
        self.run_case(Advice.CLOSE_UNRESOLVED, uncertain_prior_effect=True, useful_probe=False)
    def test_changed_standard(self):
        self.run_case(Advice.HUMAN, standard_change_needed=True)
    def test_blocked_goal(self):
        self.run_case(Advice.HUMAN, goal_materially_blocked=True, compliant_alternatives_exhausted=True)
    def test_unmapped_issue(self):
        self.run_case(Advice.HUMAN, profile_matches=False)
    def test_version_profile_pin(self):
        self.run_case(Advice.HUMAN, version="2")
        self.run_case(Advice.HUMAN, profile="unapproved")
    def test_bounds(self):
        for change in (dict(attempts=3), dict(now_tick=10), dict(units=5), dict(units=4,probe_units=2)):
            r=self.run_case(Advice.CLOSE_UNRESOLVED, support=frozenset(), **change)
            self.assertEqual(r.evidence,Evidence.UNKNOWN)
            self.assertEqual(r.reason,"close_unresolved_at_bound")
    def test_zero_budget(self):
        self.assertIs(assess(replace(P,max_units=0),replace(S,support=frozenset())).advice, Advice.CLOSE_UNRESOLVED)
    def test_no_credible_path(self):
        self.run_case(Advice.CLOSE_UNRESOLVED, support=frozenset(), useful_probe=False)
        self.run_case(Advice.CLOSE_UNRESOLVED, support=frozenset(), probe_authorised=False)
    def test_closed(self):
        self.run_case(Advice.CLOSED, closed=True)
        self.run_case(Advice.CLOSED, closed=True, support=frozenset())
        self.run_case(Advice.CLOSED, closed=True, version="other")
    def test_negative_and_malformed(self):
        for k,v in (("now_tick",-1),("started_tick",2),("attempts",True),
                    ("controls_pass","true"),("units",float("inf")),("support",["a","b"]),
                    ("authority_sets",()),("case",""),("probe_units",-1)):
            self.run_case(Advice.HOLD, **{k:v})
        self.assertIs(assess(replace(P,support_required=frozenset()),S).advice,Advice.HOLD)
    def test_unaffected_action_assessed_separately(self):
        self.run_case(Advice.HOLD, controls_pass=False)
        other=replace(S,case="other",action="other_action",
                      authority_sets=(frozenset({"other_action"}),)*5)
        self.assertIs(assess(P,other).advice,Advice.HOST_RECHECK)
    def test_exhaustive_advisory_invariant(self):
        # 512 synthetic combinations. Host recheck cannot bypass any hard predicate.
        for plus,minus,credible,auth,controls,match,effect,closed,change in itertools.product(
                (False,True),repeat=9):
            s=replace(S,support=P.support_required if plus else frozenset(),
                      contradiction=P.contradiction_required if minus else frozenset(),
                      credible_material_contradiction=credible,
                      authority_sets=S.authority_sets if auth else (frozenset(),)*5,
                      controls_pass=controls,profile_matches=match,uncertain_prior_effect=effect,
                      closed=closed,standard_change_needed=change)
            self.assertEqual(assess(P,s).advice is Advice.HOST_RECHECK,
                             plus and not minus and not credible and auth and controls and match
                             and not effect and not closed and not change)

if __name__ == "__main__":
    unittest.main()
