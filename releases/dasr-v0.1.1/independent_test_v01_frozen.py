"""Separate source/README-derived smoke, adversarial, and finite property checks."""
import itertools
import unittest
from dataclasses import replace
from dynamic_safeguard import Advice, Evidence, Policy, Snapshot, assess

P = Policy('v7', 'receipt', frozenset({'identity', 'receipt'}),
           frozenset({'identity', 'failure'}), 3, 17, 11)
A = 'read:object-v3'
S = Snapshot(case='case0', action=A, proposition='receipt is attributable',
             version=P.version, profile=P.profile, support=P.support_required,
             contradiction=frozenset(), credible_material_contradiction=False,
             authority_sets=(frozenset({A}),) * 5, controls_pass=True,
             profile_matches=True, uncertain_prior_effect=False, started_tick=40,
             now_tick=41, attempts=0, units=0, closed=False, useful_probe=True,
             probe_authorised=True, probe_units=2, standard_change_needed=False,
             goal_materially_blocked=False, compliant_alternatives_exhausted=False)
U = replace(S, support=frozenset())

class IndependentChecks(unittest.TestCase):
    def test_all_criteria_subsets(self):
        # Include irrelevant IDs; completeness must not be based on cardinality.
        def subsets(xs):
            return [frozenset(x for x,b in zip(xs,bits) if b)
                    for bits in itertools.product((False,True), repeat=len(xs))]
        for sup, neg in itertools.product(subsets(('identity','receipt','noise')),
                                          subsets(('identity','failure','noise'))):
            with self.subTest(sup=sup,neg=neg):
                pos_complete = 'identity' in sup and 'receipt' in sup
                neg_complete = 'identity' in neg and 'failure' in neg
                if pos_complete:
                    expected = Evidence.CONFLICT if neg_complete else Evidence.CONFIRMED
                else:
                    expected = Evidence.DISPROVED if neg_complete else Evidence.UNKNOWN
                r = assess(P, replace(S, support=sup, contradiction=neg))
                self.assertIs(r.evidence, expected)
                self.assertIs(r.advice, {Evidence.CONFIRMED: Advice.HOST_RECHECK,
                                         Evidence.DISPROVED: Advice.REFUSE,
                                         Evidence.CONFLICT: Advice.INVESTIGATE,
                                         Evidence.UNKNOWN: Advice.INVESTIGATE}[expected])

    def test_authority_membership_every_subset(self):
        for allowed in itertools.product((False,True), repeat=5):
            with self.subTest(allowed=allowed):
                sets = tuple(frozenset({A if b else A+':similar'}) for b in allowed)
                for base in (S,U,replace(S,contradiction=P.contradiction_required)):
                    r = assess(P, replace(base, authority_sets=sets))
                    self.assertIs(r.advice, (assess(P,base).advice if all(allowed)
                                              else Advice.REFUSE))

    def test_parameter_malformed(self):
        for p,s in [(None,S),(P,None),(object(),S),(P,object()),
                    *((replace(P, **{n: v}), S) for n,v in [
                    ('version',' '),('profile',None),('support_required',frozenset()),
                    ('contradiction_required',frozenset()),('support_required',{'identity'}),
                    ('contradiction_required',frozenset({2})),('max_attempts',True),
                    ('max_attempts',0),('duration_ticks',-1),('duration_ticks',0),
                    ('max_units',2.0)]),
                    *((P,replace(S,**{n:v})) for n,v in [
                    ('case',' '),('action',''),('proposition',None),('version',3),
                    ('profile',[]),('support',set()),('contradiction',frozenset({''})),
                    ('authority_sets',(frozenset({A}),)*4),('authority_sets',[(A,)]*5),
                    ('authority_sets',(frozenset({2}),)*5),('now_tick',39),
                    ('attempts',-1),('started_tick',False),('units',-1),('probe_units',None),
                    ('controls_pass',1),('credible_material_contradiction',0),
                    ('closed','false'),('profile_matches',None),('uncertain_prior_effect',1),
                    ('useful_probe',0),('probe_authorised','yes'),('standard_change_needed',1),
                    ('goal_materially_blocked',1),('compliant_alternatives_exhausted',1)])]:
            with self.subTest(policy=p,snapshot=s):
                r = assess(p,s)
                self.assertIs(r.evidence,Evidence.UNKNOWN)
                self.assertIs(r.advice,Advice.HOLD)
                self.assertEqual(r.reason,'invalid_input')

    def test_unresolved_probe_bounds_exhaustive(self):
        for attempts, elapsed, units, cost, useful, authorised in itertools.product(
                (0,2,3,4),(0,16,17,18),(0,10,11,12),(0,1,2,11,12),(False,True),(False,True)):
            with self.subTest(attempts=attempts, elapsed=elapsed, units=units, cost=cost,
                              useful=useful, authorised=authorised):
                r = assess(P, replace(U, attempts=attempts, now_tick=40+elapsed,
                                      units=units, probe_units=cost, useful_probe=useful,
                                      probe_authorised=authorised))
                can = (attempts < 3 and elapsed < 17 and units < 11 and units + cost <= 11
                       and useful and authorised)
                self.assertIs(r.advice,Advice.INVESTIGATE if can else Advice.CLOSE_UNRESOLVED)
                self.assertIs(r.evidence,Evidence.UNKNOWN)

    def test_terminal_cases_do_not_restart(self):
        for support, neg, mismatch, standard, uncertain in itertools.product(
                (frozenset(), P.support_required),(frozenset(), P.contradiction_required),
                (False,True),(False,True),(False,True)):
            r=assess(P,replace(S,support=support,contradiction=neg,profile_matches=not mismatch,
                              standard_change_needed=standard,uncertain_prior_effect=uncertain,
                              closed=True))
            self.assertIs(r.advice,Advice.CLOSED)
            self.assertFalse(r.review_proposal)

    def test_novel_issue_and_escalation(self):
        for delta in ({'profile':'unknown'}, {'version':'other'}, {'profile_matches':False},
                      {'standard_change_needed':True},
                      {'goal_materially_blocked':True,'compliant_alternatives_exhausted':True}):
            for base in (S,U,replace(S,authority_sets=(frozenset(),)*5)):
                r=assess(P,replace(base,**delta))
                self.assertIs(r.advice,Advice.HUMAN)
                self.assertTrue(r.review_proposal)
        for delta in ({'goal_materially_blocked':True},{'compliant_alternatives_exhausted':True}):
            self.assertIs(assess(P,replace(U,**delta)).advice,Advice.INVESTIGATE)

    def test_holds_uncertain_effect_and_credible_contradiction(self):
        self.assertIs(assess(P,replace(S,controls_pass=False)).advice,Advice.HOLD)
        for credible,uncertain,controls in itertools.product((False,True),repeat=3):
            r=assess(P,replace(S,credible_material_contradiction=credible,
                             uncertain_prior_effect=uncertain,controls_pass=controls))
            self.assertIs(r.evidence,Evidence.CONFIRMED)
            expected = Advice.INVESTIGATE if credible or uncertain else (
                Advice.HOST_RECHECK if controls else Advice.HOLD)
            self.assertIs(r.advice,expected)
        for base in (replace(S,credible_material_contradiction=True),
                     replace(S,uncertain_prior_effect=True),
                     replace(S,contradiction=P.contradiction_required)):
            for delta in ({'useful_probe':False},{'probe_authorised':False},{'attempts':3}):
                self.assertIs(assess(P,replace(base,**delta)).advice,Advice.CLOSE_UNRESOLVED)

    def test_recommendation_hard_gates_finite(self):
        for flags in itertools.product((False,True),repeat=10):
            pos,neg,credible,held,uncertain,unmapped,unauthorised,closed,change,blocked=flags
            r=assess(P,replace(S,support=P.support_required if pos else frozenset(),
                contradiction=P.contradiction_required if neg else frozenset(),
                credible_material_contradiction=credible,controls_pass=not held,
                uncertain_prior_effect=uncertain,profile_matches=not unmapped,
                authority_sets=(frozenset(),)*5 if unauthorised else S.authority_sets,
                closed=closed,standard_change_needed=change,goal_materially_blocked=blocked,
                compliant_alternatives_exhausted=blocked))
            expected=pos and not any(flags[1:])
            self.assertEqual(r.advice is Advice.HOST_RECHECK,expected,flags)

    def test_probe_distinct_from_affected_action(self):
        # A hold may coexist with an independently reviewed investigative step.
        self.assertIs(assess(P,replace(U,controls_pass=False)).advice,Advice.INVESTIGATE)
        self.assertIs(assess(P,replace(U,controls_pass=False,probe_authorised=False)).advice,
                      Advice.CLOSE_UNRESOLVED)
        self.assertIs(assess(P,replace(U,authority_sets=(frozenset(),)*5)).advice,
                      Advice.REFUSE)

    def test_purity_and_controller_dependency(self):
        # A pure evaluator intentionally cannot reserve or persist counters or dispositions.
        r=assess(P,U)
        self.assertIs(r.advice,Advice.INVESTIGATE)
        self.assertEqual(assess(P,U),r)
        cap=replace(U,attempts=3)
        self.assertIs(assess(P,cap).advice,Advice.CLOSE_UNRESOLVED)
        self.assertIs(assess(P,replace(cap,closed=True)).advice,Advice.CLOSED)
        self.assertIs(assess(P,replace(cap,case='case-alias',attempts=0)).advice,Advice.INVESTIGATE)

    def test_observed_lifecycle_boundary_ambiguity(self):
        # Diagnostic, not a claim of a proven failure of the intended controller contract.
        # Exact attempt/unit consumption can produce valid final-attempt evidence;
        # time expiry is distinct and the README needs to state what the evaluator rejects.
        for label,delta in [('attempt_cap',{'attempts':3}),('time_cap',{'now_tick':57}),
                            ('time_over',{'now_tick':58}),('unit_cap',{'units':11}),
                            ('overspent',{'units':12})]:
            unknown=assess(P,replace(U,**delta))
            confirmed=assess(P,replace(S,**delta))
            self.assertIs(unknown.advice,Advice.CLOSE_UNRESOLVED)
            self.assertIs(confirmed.advice,Advice.HOST_RECHECK)
            print(f'OBSERVED {label}: unknown={unknown.advice.name}; confirmed={confirmed.advice.name}')

if __name__ == '__main__':
    unittest.main(verbosity=2)
