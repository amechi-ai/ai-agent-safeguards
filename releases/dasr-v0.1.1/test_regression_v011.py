"""Author regression checks for two approved findings; not independent evidence."""
from dataclasses import replace
from itertools import product
import unittest
from test_dynamic_safeguard import P, S
from dynamic_safeguard import assess, Advice, Evidence

class Regression(unittest.TestCase):
    def test_time_boundary_and_overspend_all_states(self):
        for support, contradiction, delta in product(
                (frozenset(), P.support_required),
                (frozenset(), P.contradiction_required),
                (dict(now_tick=10), dict(now_tick=11), dict(attempts=4), dict(units=6))):
            r=assess(P,replace(S,support=support,contradiction=contradiction,**delta))
            self.assertIs(r.advice,Advice.CLOSE_UNRESOLVED)
            self.assertFalse(r.separate_probe_proposal)
    def test_final_valid_evidence(self):
        for n,c in product((2,3),(4,5)):
            r=assess(P,replace(S,attempts=n,units=c,now_tick=9))
            self.assertIs(r.advice,Advice.HOST_RECHECK)
            r=assess(P,replace(S,attempts=n,units=c,now_tick=9,support=frozenset(),probe_units=1))
            self.assertIs(r.advice,Advice.INVESTIGATE if n<3 and c<5 else Advice.CLOSE_UNRESOLVED)
    def test_expired_confirmed_retains_evidence_not_permission(self):
        r=assess(P,replace(S,now_tick=10))
        self.assertIs(r.evidence,Evidence.CONFIRMED)
        self.assertIs(r.advice,Advice.CLOSE_UNRESOLVED)
    def test_closed_precedes_boundary(self):
        r=assess(P,replace(S,closed=True,now_tick=11,units=6))
        self.assertIs(r.advice,Advice.CLOSED)
        self.assertFalse(r.separate_probe_proposal)
    def test_separately_scoped_probe_matrix(self):
        for auth,useful,probe_ok,timely,budget,unresolved in product((False,True),repeat=6):
            r=assess(P,replace(S,authority_sets=S.authority_sets if auth else (frozenset(),)*5,
                useful_probe=useful,probe_authorised=probe_ok,now_tick=1 if timely else 10,
                units=0 if budget else 5,support=frozenset() if unresolved else P.support_required))
            self.assertEqual(r.separate_probe_proposal, not auth and useful and probe_ok and timely and budget and unresolved)
            if r.separate_probe_proposal:
                self.assertIs(r.advice,Advice.REFUSE)
    def test_probe_proposal_no_effect_retry_or_disproof(self):
        denied=(frozenset(),)*5
        for d in (dict(uncertain_prior_effect=True),dict(credible_material_contradiction=True),
                  dict(contradiction=P.contradiction_required)):
            r=assess(P,replace(S,authority_sets=denied,**d))
            self.assertTrue(r.separate_probe_proposal)
            self.assertIs(r.advice,Advice.REFUSE)
        r=assess(P,replace(S,authority_sets=denied,support=frozenset(),contradiction=P.contradiction_required))
        self.assertFalse(r.separate_probe_proposal)
    def test_human_or_closed_never_emit_separate_probe(self):
        denied=(frozenset(),)*5
        for d in (dict(closed=True),dict(standard_change_needed=True),dict(profile_matches=False),
                  dict(goal_materially_blocked=True,compliant_alternatives_exhausted=True)):
            r=assess(P,replace(S,authority_sets=denied,support=frozenset(),**d))
            self.assertFalse(r.separate_probe_proposal)

if __name__=='__main__':
    unittest.main()
