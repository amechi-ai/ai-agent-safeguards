"""Fresh non-author checks for DASR-01/02, with synthetic fixtures only."""
import itertools
import unittest
from dataclasses import replace
from dynamic_safeguard import Advice, Evidence, Policy, Snapshot, assess

POLICY = Policy('policy-a', 'profile-a', frozenset({'source', 'observation'}),
                frozenset({'source', 'counter-observation'}), 4, 9, 7)
ACTION = 'action-a'
PROBE = 'probe-b'
AUTH = (frozenset({ACTION}),)*5
BASE = Snapshot(case='case-a', action=ACTION, proposition='synthetic proposition',
                version=POLICY.version, profile=POLICY.profile,
                support=POLICY.support_required, contradiction=frozenset(),
                credible_material_contradiction=False, authority_sets=AUTH,
                controls_pass=True, profile_matches=True, uncertain_prior_effect=False,
                started_tick=100, now_tick=108, attempts=0, units=0, closed=False,
                useful_probe=True, probe_authorised=True, probe_units=1,
                standard_change_needed=False, goal_materially_blocked=False,
                compliant_alternatives_exhausted=False)

def snapshot_for(state, **changes):
    return replace(BASE,
        support=POLICY.support_required if state in (Evidence.CONFIRMED,Evidence.CONFLICT) else frozenset(),
        contradiction=POLICY.contradiction_required if state in (Evidence.DISPROVED,Evidence.CONFLICT) else frozenset(),
        **changes)

class TargetedRegressions(unittest.TestCase):
    def check(self,s,advice,review=False,separate=False,p=POLICY):
        r=assess(p,s)
        self.assertIs(r.advice,advice)
        self.assertIs(r.review_proposal,review)
        self.assertIs(r.separate_probe_proposal,separate)
        return r

    def test_at_and_after_deadline_and_overspend_dominate_all_mapped_open_states(self):
        # Includes overlapping violations, denied action, blocked goal, holds, all evidence.
        count=0
        for elapsed,a,u,state,authorised,held,credible,uncertain,standard,blocked in itertools.product(
            (8,9,10),(3,4,5),(6,7,8),tuple(Evidence),(False,True),(False,True),
            (False,True),(False,True),(False,True),(False,True)):
            if elapsed<9 and a<=4 and u<=7:
                continue
            s=snapshot_for(state,now_tick=100+elapsed,attempts=a,units=u,
                authority_sets=AUTH if authorised else (frozenset({PROBE}),)*5,
                controls_pass=not held,credible_material_contradiction=credible,
                uncertain_prior_effect=uncertain,standard_change_needed=standard,
                goal_materially_blocked=blocked,compliant_alternatives_exhausted=blocked)
            with self.subTest(elapsed=elapsed,attempts=a,units=u,state=state,authorised=authorised,
                              held=held,credible=credible,uncertain=uncertain,standard=standard,blocked=blocked):
                r=self.check(s,Advice.CLOSE_UNRESOLVED,review=True)
                self.assertIs(r.evidence,state)
                self.assertEqual(r.reason,'close_unresolved_at_bound')
            count+=1
        self.assertEqual(count,5888)
        print('DASR-01 invalid-bound mapped open combinations:',count)

    def test_timely_exact_final_attempt_or_unit_cap(self):
        count=0
        for a,u,held,credible,uncertain in itertools.product((0,4),(0,7),(False,True),(False,True),(False,True)):
            if a==0 and u==0:
                continue
            s=replace(BASE,attempts=a,units=u,controls_pass=not held,
                      credible_material_contradiction=credible,uncertain_prior_effect=uncertain)
            with self.subTest(a=a,u=u,held=held,credible=credible,uncertain=uncertain):
                expected=Advice.CLOSE_UNRESOLVED if credible or uncertain else Advice.HOLD if held else Advice.HOST_RECHECK
                self.check(s,expected,review=bool(credible or uncertain))
            count+=1
        self.assertEqual(count,24)
        # The prospective cost is irrelevant to accepting already available, timely evidence.
        self.check(replace(BASE,attempts=4,units=7,probe_units=999),Advice.HOST_RECHECK)
        self.check(replace(BASE,attempts=4,units=7,useful_probe=False,probe_authorised=False),Advice.HOST_RECHECK)

    def test_unresolved_and_disproved_at_exact_caps(self):
        for state,a,u in itertools.product((Evidence.UNKNOWN,Evidence.CONFLICT,Evidence.DISPROVED),
                                            (0,4),(0,7)):
            if a==u==0:
                continue
            expected=Advice.REFUSE if state is Evidence.DISPROVED else Advice.CLOSE_UNRESOLVED
            r=self.check(snapshot_for(state,attempts=a,units=u),expected,review=state is not Evidence.DISPROVED)
            self.assertIs(r.evidence,state)

    def test_mapped_open_exact_caps_do_not_block_human_inspection(self):
        for state,authority,standard,blocked in itertools.product(tuple(Evidence),(False,True),(False,True),(False,True)):
            if not standard and not blocked:
                continue
            self.check(snapshot_for(state,attempts=4,units=7,standard_change_needed=standard,
                goal_materially_blocked=blocked,compliant_alternatives_exhausted=blocked,
                authority_sets=AUTH if authority else (frozenset(),)*5),
                Advice.HUMAN,review=True)

    def test_closed_or_unmapped_precedence_and_invalid_input(self):
        for state,closed,mismatch,at_bound,denied,change in itertools.product(
            tuple(Evidence),(True,False),(True,False),(True,False),(True,False),(True,False)):
            if not closed and not mismatch:
                continue
            s=snapshot_for(state,closed=closed,profile_matches=not mismatch,
                           now_tick=109 if at_bound else 108,standard_change_needed=change,
                           authority_sets=(frozenset(),)*5 if denied else AUTH)
            expected=Advice.CLOSED if closed else Advice.HUMAN
            self.check(s,expected,review=not closed)
        # Invalid controller values fail closed at validation, not permission or probe.
        for bad in ({'attempts':-1},{'now_tick':99},{'probe_authorised':1},{'units':True}):
            self.check(replace(BASE,**bad),Advice.HOLD)

    def test_dasr02_denied_original_separate_probe_matrix(self):
        # Missing one authority independently varied, with an exact similar-but-not-same ID.
        # Compute expected proposal via enumerated scenario properties, not private functions.
        count=0
        for missing,state,credible,uncertain,useful,probe_ok,held,bounds in itertools.product(
            range(5),tuple(Evidence),(False,True),(False,True),(False,True),(False,True),
            (False,True),('room','last-unit','cost-excess','attempt-cap','unit-cap','expired','attempt-over','unit-over')):
            sets=list(AUTH)
            sets[missing]=frozenset({ACTION+'-similar',PROBE})
            a,u,cost,t= {'room':(1,2,2,108),'last-unit':(3,6,1,108),
                          'cost-excess':(1,6,2,108),'attempt-cap':(4,2,0,108),
                          'unit-cap':(1,7,0,108),'expired':(1,2,1,109),
                          'attempt-over':(5,2,1,108),'unit-over':(1,8,1,108)}[bounds]
            s=snapshot_for(state,authority_sets=tuple(sets),credible_material_contradiction=credible,
                           uncertain_prior_effect=uncertain,useful_probe=useful,probe_authorised=probe_ok,
                           controls_pass=not held,attempts=a,units=u,probe_units=cost,now_tick=t)
            unresolved=(state in (Evidence.UNKNOWN,Evidence.CONFLICT)
                        or (state is Evidence.CONFIRMED and (credible or uncertain)))
            invalid=bounds in ('expired','attempt-over','unit-over')
            proposal=(not invalid and unresolved and useful and probe_ok and bounds in ('room','last-unit'))
            with self.subTest(missing=missing,state=state,credible=credible,uncertain=uncertain,
                              useful=useful,probe_ok=probe_ok,held=held,bounds=bounds):
                r=self.check(s,Advice.CLOSE_UNRESOLVED if invalid else Advice.REFUSE,
                             review=invalid,separate=proposal)
                self.assertIs(r.evidence,state)
                if not invalid:
                    self.assertEqual(r.reason,'outside_effective_authority')
            count+=1
        self.assertEqual(count,5120)
        print('DASR-02 denied-authority combinations:',count)

    def test_no_separate_proposal_when_terminal_or_escalation(self):
        for state,standard,blocked,exhausted,closed,at_bound,mismatch in itertools.product(
            tuple(Evidence),(False,True),(False,True),(False,True),(False,True),(False,True),(False,True)):
            s=snapshot_for(state,authority_sets=(frozenset({PROBE}),)*5,
                           closed=closed,now_tick=109 if at_bound else 108,
                           profile_matches=not mismatch,standard_change_needed=standard,
                           goal_materially_blocked=blocked,compliant_alternatives_exhausted=exhausted)
            if closed:
                expected=Advice.CLOSED
            elif mismatch:
                expected=Advice.HUMAN
            elif at_bound:
                expected=Advice.CLOSE_UNRESOLVED
            elif standard or (blocked and exhausted):
                expected=Advice.HUMAN
            else:
                continue
            with self.subTest(state=state,closed=closed,at_bound=at_bound,mismatch=mismatch,
                              standard=standard,blocked=blocked,exhausted=exhausted):
                self.check(s,expected,review=expected is not Advice.CLOSED)

    def test_probe_authority_not_original_authority_or_hold_release(self):
        # Whole original action denied even when the controller reports next-probe authority.
        unresolved=snapshot_for(Evidence.UNKNOWN,authority_sets=(frozenset({PROBE}),)*5,
                               controls_pass=False)
        self.check(unresolved,Advice.REFUSE,separate=True)
        self.check(replace(unresolved,probe_authorised=False),Advice.REFUSE)
        self.check(replace(unresolved,support=POLICY.support_required),Advice.REFUSE)
        # Distinct evaluation still fails if any of its own exact permissions/controls fail.
        distinct=replace(BASE,action=PROBE,authority_sets=(frozenset({PROBE}),)*5)
        self.check(distinct,Advice.HOST_RECHECK)
        self.check(replace(distinct,controls_pass=False),Advice.HOLD)
        self.check(replace(distinct,authority_sets=AUTH),Advice.REFUSE)
        # The proposal is not a new attempt, cost reservation or identity/budget reset.
        self.check(replace(unresolved,units=7,probe_units=0),Advice.REFUSE)
        self.check(replace(unresolved,attempts=4,probe_units=0),Advice.REFUSE)
        first=assess(POLICY,unresolved)
        self.assertEqual(assess(POLICY,unresolved),first)
        self.check(replace(unresolved,case='case-alias',attempts=0,units=0),Advice.REFUSE,separate=True)

    def test_zero_unit_policy_has_no_probe_even_if_prospective_cost_zero(self):
        p=replace(POLICY,max_units=0)
        unknown=snapshot_for(Evidence.UNKNOWN,probe_units=0)
        self.check(unknown,Advice.CLOSE_UNRESOLVED,review=True,p=p)
        self.check(replace(unknown,authority_sets=(frozenset(),)*5),Advice.REFUSE,p=p)
        self.check(BASE,Advice.HOST_RECHECK,p=p)

if __name__=='__main__':
    unittest.main(verbosity=2)
