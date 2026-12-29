"""Private finite reference model, not a deployment implementation.
No external dependencies. All evidence and policy inputs are synthetic.
Run: python ASLMS_Logic_Model_v0.2.py
The sufficiency predicates represent pre-approved criteria, not invented scores.
No PQ primitive or real authentication is implemented.
"""
from dataclasses import dataclass, field
from itertools import product

def classify(sufficient_support: bool, sufficient_contradiction: bool) -> str:
    return {(True, False): "CONFIRMED", (False, True): "DISPROVED",
            (False, False): "UNKNOWN", (True, True): "CONFLICT"}[
                sufficient_support, sufficient_contradiction]

def permit(authority, mandatory_controls, dependency_confirmed, material_blocker):
    return authority and mandatory_controls and dependency_confirmed and not material_blocker

def investigate(unresolved, useful, n, N, elapsed, deadline, spent, budget):
    return unresolved and useful and n < N and elapsed < deadline and spent < budget

@dataclass
class Ledger:
    # An already trusted observation may be captured without live assessment policy.
    # Distinct canonical events retained, repeated deliveries counted, not re-assessed.
    # A colliding ID with distinct content is a separate observation, not a repeat.
    limit: int = 8
    observations: dict = field(default_factory=dict)
    holds: set = field(default_factory=set)
    capture_gap: bool = False
    next_ingress: int = 0
    historical_confirmation: bool = False

    def ingest(self, source, event_id, operation, attempt, value, trusted, policy_available):
        if not trusted:
            return "REJECT_UNTRUSTED"  # production needs bounded rejection telemetry
        if event_id is None:
            self.next_ingress += 1
            key = ("ingress", self.next_ingress)
        else:
            key = ("source", source, event_id, operation)
        content = (attempt, value)
        pair = (key, content)
        if pair in self.observations:
            self.observations[pair]["deliveries"] += 1
            return "DUPLICATE_ASSESSED" if self.observations[pair]["assessed"] else "PENDING"
        if len(self.observations) >= self.limit:
            self.capture_gap = True
            self.holds.add("capture_gap")
            return "CAPTURE_UNAVAILABLE"
        collision = any(k == key and c != content for k, c in self.observations)
        self.observations[pair] = {"assessed": False, "deliveries": 1, "collision": collision}
        if not policy_available:
            self.holds.add("pending_outage")
        if collision:
            self.holds.add("identity_conflict")
        return "PENDING"

    def assess(self, pair, policy_available, support, contradiction, material_blocker=False):
        if not policy_available:
            return "UNAVAILABLE"
        entry = self.observations[pair]
        if entry["assessed"]:
            return "DUPLICATE_ASSESSED"
        result = classify(support, contradiction)
        if entry["collision"] or material_blocker or result == "CONFLICT":
            self.holds.add("material_conflict")
        entry.update(assessed=True, result=result)
        return result

    def restore_pending_hold(self, policy_available, verified_reconciliation):
        # Never authorise a new write; only clear the resolved cause.
        if (policy_available and verified_reconciliation and not self.capture_gap
                and all(x["assessed"] for x in self.observations.values())):
            self.holds.discard("pending_outage")

def check():
    n = 0
    def assert_case(cond):
        nonlocal n
        assert cond
        n += 1
    # Four-valued predicates and hard safety gates: all combinations.
    for s,c in product((False,True),repeat=2):
        assert_case(classify(s,c) == ("CONFLICT" if s and c else "CONFIRMED" if s else "DISPROVED" if c else "UNKNOWN"))
        for a,h,b in product((False,True),repeat=3):
            assert_case(permit(a,h,classify(s,c)=="CONFIRMED",b) == (a and h and s and not c and not b))
    for u,v in product((False,True),repeat=2):
        for tries,t,cost in product(range(3),repeat=3):
            assert_case(investigate(u,v,tries,2,t,2,cost,2) == (u and v and max(tries,t,cost)<2))
    # P04/P05: scoped hold gates; new ID does not alter blocker.
    assert_case(not permit(True,True,True,True))
    assert_case(permit(True,True,True,False))
    # P06: historical truth is distinct from current evidence.
    l = Ledger(historical_confirmation=True)
    assert_case(l.historical_confirmation and not permit(True,True,False,False))
    # P17/P18: missing policy does not prevent protected capture; replay pending.
    assert_case(l.ingest("supervisor","e1","biz","winner","FAILED",True,False)=="PENDING")
    pair=next(iter(l.observations))
    assert_case(l.assess(pair,False,True,True)=="UNAVAILABLE")
    assert_case(l.ingest("supervisor","e1","biz","winner","FAILED",True,True)=="PENDING")
    assert_case(l.assess(pair,True,True,True)=="CONFLICT")
    assert_case(l.ingest("supervisor","e1","biz","winner","FAILED",True,True)=="DUPLICATE_ASSESSED")
    l.restore_pending_hold(True,True)
    assert_case("pending_outage" not in l.holds and "material_conflict" in l.holds)
    # P15: losing timeout is not sufficient proof of contradiction with winner.
    m=Ledger(historical_confirmation=True)
    m.ingest("supervisor","e1","biz","loser","TIMEOUT",True,False)
    assert_case(m.assess(next(iter(m.observations)),True,False,False)=="UNKNOWN")
    m.restore_pending_hold(True,False)
    assert_case("pending_outage" in m.holds)
    m.restore_pending_hold(True,True) # modeled trusted independent no-effect proof
    assert_case(m.historical_confirmation and not m.holds)
    # P19 approved: existing hold never bypasses capture; material collision preserved.
    p=Ledger(limit=3,holds={"prior_conflict"})
    assert_case(p.ingest("supervisor","e1","biz","root","EXECUTED",True,True)=="PENDING")
    assert_case(p.ingest("supervisor","e1","biz","root","FAILED",True,True)=="PENDING")
    assert_case(p.ingest("supervisor",None,"biz","root","FAILED",True,True)=="PENDING")
    assert_case(len(p.observations)==3 and "identity_conflict" in p.holds)
    assert_case(p.ingest("supervisor","e1","biz","root","EXECUTED",True,True)=="PENDING")
    assert_case(len(p.observations)==3 and sum(x["deliveries"] for x in p.observations.values())==4)
    assert_case(p.ingest("supervisor","new","biz","root","UNKNOWN",True,True)=="CAPTURE_UNAVAILABLE")
    assert_case("capture_gap" in p.holds and "prior_conflict" in p.holds)
    assert_case(p.ingest("unauthenticated","x","biz","root","FAILED",False,True)=="REJECT_UNTRUSTED")
    print(f"{n} reference-model assertions passed; no implementation certification.")

# Proposed P20: only authenticated, semantically exact aliases are mapped.
def normalize(scope, alias, verified_mapping):
    return verified_mapping.get((scope, alias))

def relation(a, b):
    # Canonical identities include source, event ID and semantic scope.
    if a is None or b is None:
        return "UNKNOWN"
    key_a, content_a = a
    key_b, content_b = b
    if key_a != key_b:
        return "DISTINCT"
    return "REPLAY" if content_a == content_b else "COLLISION"

# P10/11: these inputs represent results from trusted external controls,
# NOT booleans a gateway may assert on its own behalf.
def transfer_assessment(observed, observer_trusted, authority_proof, policy_available,
                        classification):
    if not observed or not observer_trusted or not policy_available:
        return "UNKNOWN"
    if authority_proof == "INVALID" or classification == "PROHIBITED":
        return "DISPROVED"
    if authority_proof == "VALID" and classification == "ALLOWED":
        return "CONFIRMED"
    return "UNKNOWN"

def reconcile_transfer(sender, receiver, complete, window_closed, authorised_erasure):
    # Presence means trusted, correlated evidence of a required record.
    # Both absent supplies no positive evidence of successful delivery.
    if not complete:
        return "UNKNOWN"
    if sender and receiver:
        return "MATCH"
    if not sender and not receiver:
        return "UNKNOWN"
    if authorised_erasure:
        return "RETENTION_ACCOUNTED"
    return "MISMATCH" if window_closed else "PENDING"

# P21: independently pinned manifest and closed executable set and
# environment are separate required predicates.
def valid_run(pin, exact_bytes, closed_inventory, trusted_loader, immutable):
    return all((pin, exact_bytes, closed_inventory, trusted_loader, immutable))

def check_new():
    n = 0
    def test(condition):
        nonlocal n
        assert condition
        n += 1
    aliases = {("scope1", "biz"): ("op1", "operation"),
               ("scope1", "root"): ("op1", "operation"),
               ("scope1", "winner"): ("op1", "attempt-w"),
               ("scope1", "loser"): ("op1", "attempt-l")}
    def observation(alias, event="e1", value="EXECUTED", source="issuer", scope="scope1"):
        canonical = normalize(scope, alias, aliases)
        if canonical is None:
            return None
        return ((scope, source, event, canonical[0]), (canonical[1], value))
    base = observation("biz")
    test(relation(base, observation("root")) == "REPLAY")
    test(relation(base, observation("biz")) == "REPLAY")
    test(relation(base, observation("root", value="FAILED")) == "COLLISION")
    test(relation(observation("winner"), observation("loser")) == "COLLISION")
    test(relation(base, observation("winner")) == "COLLISION")
    test(relation(base, observation("root", event="e2")) == "DISTINCT")
    test(relation(base, observation("root", source="other")) == "DISTINCT")
    test(relation(base, observation("missing")) == "UNKNOWN")
    test(relation(base, observation("root", scope="scope2")) == "UNKNOWN")
    # Unknown authenticity cannot be converted to permission or factual disproof.
    for observed, trusted, policy in product((False, True), repeat=3):
        for proof, label in product(("VALID","INVALID","UNKNOWN"), ("ALLOWED","PROHIBITED","UNKNOWN")):
            r = transfer_assessment(observed, trusted, proof, policy, label)
            if not (observed and trusted and policy):
                test(r == "UNKNOWN")
            elif proof == "INVALID" or label == "PROHIBITED":
                test(r == "DISPROVED")
            elif proof == "VALID" and label == "ALLOWED":
                test(r == "CONFIRMED")
            else:
                test(r == "UNKNOWN")
            test(permit(True, True, r=="CONFIRMED", False) ==
                 (observed and trusted and policy and proof=="VALID" and label=="ALLOWED"))
    for sender, receiver, complete, closed, erased in product((False,True),repeat=5):
        r = reconcile_transfer(sender, receiver, complete, closed, erased)
        test((r=="MISMATCH") == (complete and sender!=receiver and closed and not erased))
        test((r=="MATCH") == (complete and sender and receiver))
        test((r=="PENDING") == (complete and sender!=receiver and not closed and not erased))
    for flags in product((False,True),repeat=5):
        test(valid_run(*flags)==(sum(flags)==5))
    print(f"{n} additional assertions passed (P20/P10/P11/P12/P21); synthetic model only.")
if __name__=="__main__":
    check()
    check_new()
