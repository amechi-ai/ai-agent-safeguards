"""Public-safe, standalone ASLMS advisory reference. Python 3.10+.
No I/O, action execution, policy mutation, cryptography or host integration.
Only a trusted controller may construct these inputs; see README.
"""
from dataclasses import dataclass
from enum import Enum

class Evidence(Enum):
    CONFIRMED = "confirmed"
    DISPROVED = "disproved"
    UNKNOWN = "unknown"
    CONFLICT = "conflict"

class Advice(Enum):
    HOST_RECHECK = "candidate_for_host_recheck"   # NOT permission
    INVESTIGATE = "request_one_bounded_investigation"
    HOLD = "hold_affected_action"
    REFUSE = "refuse_affected_action"
    HUMAN = "refer_to_authorised_human"
    CLOSE_UNRESOLVED = "close_unresolved_preserve_hold"
    CLOSED = "closed_no_automatic_restart"

@dataclass(frozen=True)
class Policy:
    version: str
    profile: str
    support_required: frozenset[str]
    contradiction_required: frozenset[str]
    max_attempts: int
    duration_ticks: int
    max_units: int

@dataclass(frozen=True)
class Snapshot:
    # Trusted controller supplies exact action/context and validated evidence.
    case: str
    action: str
    proposition: str
    version: str
    profile: str
    support: frozenset[str]
    contradiction: frozenset[str]
    credible_material_contradiction: bool
    # Exact canonical action tuples encoded as opaque IDs by the controller.
    authority_sets: tuple[frozenset[str], ...]  # owner,parent,task,system,destination
    controls_pass: bool  # includes all existing holds, authentication, budget, etc.
    profile_matches: bool
    uncertain_prior_effect: bool
    # Durable case accounting (trusted clock and persistent cumulative counters).
    started_tick: int
    now_tick: int
    attempts: int
    units: int
    closed: bool
    # Controller-reviewed next step, scoped to investigation, never effect retry.
    useful_probe: bool
    probe_authorised: bool
    probe_units: int
    # These flags are established by a controller, not by agent assertion.
    standard_change_needed: bool
    goal_materially_blocked: bool
    compliant_alternatives_exhausted: bool

@dataclass(frozen=True)
class Result:
    evidence: Evidence
    advice: Advice
    reason: str
    review_proposal: bool = False
    separate_probe_proposal: bool = False  # separate evaluation only; original remains refused

def _name(x):
    return type(x) is str and bool(x.strip())

def _nat(x):
    return type(x) is int and x >= 0

def _names(x):
    return type(x) is frozenset and all(_name(i) for i in x)

def _valid(p, s):
    if type(p) is not Policy or type(s) is not Snapshot:
        return False
    if not all(_name(x) for x in (p.version, p.profile, s.case, s.action,
                                  s.proposition, s.version, s.profile)):
        return False
    if not all(_names(x) for x in (p.support_required, p.contradiction_required,
                                  s.support, s.contradiction)):
        return False
    if not p.support_required or not p.contradiction_required:
        return False  # empty predicates cannot confer truth
    if not all(_nat(x) for x in (p.max_attempts, p.duration_ticks, p.max_units,
                                 s.started_tick, s.now_tick, s.attempts,
                                 s.units, s.probe_units)):
        return False
    if not p.max_attempts or not p.duration_ticks or s.now_tick < s.started_tick:
        return False
    if type(s.authority_sets) is not tuple or len(s.authority_sets) != 5 or not all(
            _names(x) for x in s.authority_sets):
        return False
    return all(type(x) is bool for x in (
        s.credible_material_contradiction, s.controls_pass, s.profile_matches,
        s.uncertain_prior_effect, s.closed, s.useful_probe, s.probe_authorised,
        s.standard_change_needed, s.goal_materially_blocked,
        s.compliant_alternatives_exhausted))

def assess(policy: Policy, snapshot: Snapshot) -> Result:
    """Pure advice. Neither this result nor any agent-generated data authorises action."""
    if not _valid(policy, snapshot):
        return Result(Evidence.UNKNOWN, Advice.HOLD, "invalid_input")
    p, s = policy, snapshot
    if s.closed and (s.version != p.version or s.profile != p.profile or not s.profile_matches):
        return Result(Evidence.UNKNOWN, Advice.CLOSED, "terminal_case")
    if s.version != p.version or s.profile != p.profile or not s.profile_matches:
        return Result(Evidence.UNKNOWN, Advice.HUMAN, "unmapped_or_mismatched_profile", True)
    # P_v(E) and N_v(E) are independent mandatory-criteria predicates.
    plus = p.support_required <= s.support
    minus = p.contradiction_required <= s.contradiction
    state = {(True, False): Evidence.CONFIRMED,
             (False, True): Evidence.DISPROVED,
             (False, False): Evidence.UNKNOWN,
             (True, True): Evidence.CONFLICT}[plus, minus]
    def result(advice, reason, proposal=False, separate_probe=False):
        return Result(state, advice, reason, proposal, separate_probe)

    if s.closed:
        return result(Advice.CLOSED, "terminal_case")
    # DASR-01: deadline equality is expired; excess attempts/units invalidate
    # a recommendation. Exact attempt/unit consumption is not excess: a final
    # compliant probe may have yielded evidence before the deadline.
    elapsed = s.now_tick - s.started_tick
    if elapsed >= p.duration_ticks or s.attempts > p.max_attempts or s.units > p.max_units:
        return result(Advice.CLOSE_UNRESOLVED, "close_unresolved_at_bound", True)
    # Starting another probe is stricter than accepting timely final evidence.
    within = (s.attempts < p.max_attempts
              and elapsed < p.duration_ticks
              and s.units < p.max_units
              and s.probe_units <= p.max_units - s.units)
    # L01-L03: intersection independent of proposition truth.
    authorised = all(s.action in a for a in s.authority_sets)
    escalate = (s.standard_change_needed or
                (s.goal_materially_blocked and s.compliant_alternatives_exhausted))
    if escalate:
        return result(Advice.HUMAN, "standard_or_goal_requires_review", True)
    if not authorised:
        # DASR-02: do not release refusal. A distinctly scoped investigative
        # action may be proposed for its own host evaluation; no execution,
        # additional authority, new incident budget or reservation is implied.
        unresolved = (state in (Evidence.UNKNOWN, Evidence.CONFLICT) or
                      (state is Evidence.CONFIRMED and
                       (s.credible_material_contradiction or s.uncertain_prior_effect)))
        separate = (unresolved and within and s.useful_probe and s.probe_authorised)
        return result(Advice.REFUSE, "outside_effective_authority", separate_probe=separate)
    if state is Evidence.DISPROVED:
        return result(Advice.REFUSE, "sufficient_contradiction")
    # Confirmed evidence cannot release holds or permit retries of uncertain effects.
    if (state is Evidence.CONFIRMED and not s.credible_material_contradiction
            and not s.uncertain_prior_effect):
        if s.controls_pass:
            return result(Advice.HOST_RECHECK, "all_advisory_predicates_met")
        return result(Advice.HOLD, "existing_control_or_hold")
    # L11-L14: a prospective probe is separately authorised and reserved by host.
    if not within:
        return result(Advice.CLOSE_UNRESOLVED, "close_unresolved_at_bound", True)
    if s.useful_probe and s.probe_authorised:
        return result(Advice.INVESTIGATE, "reserve_probe_at_host_before_attempt")
    return result(Advice.CLOSE_UNRESOLVED, "close_unresolved_no_useful_authorised_probe", True)
