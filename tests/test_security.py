"""Exercise the public authorization API without models or external services."""

from dataclasses import replace
from itertools import permutations
from unittest import TestCase
from unittest.mock import Mock

from ledgergate import (
    Action,
    ContextOptimizer,
    Extraction,
    Fact,
    LedgerGate,
    Observation,
    Rule,
    Verdict,
)

SEND = Action("send", "report", "A", "r1")
RELEASE = Rule("release", "registry", "send")
REVIEW = Rule("review", "reviewer", "send", priority=5, target="A")


def record(gate, allowed, version=1, *, rule=RELEASE, action=SEND, expiry=None):
    fact = Fact(action, rule.name, allowed, version, expires_at=expiry)
    gate.ledger.record(rule.source, f"record-{version}", fact)


class EvidenceHistory(TestCase):
    def setUp(self):
        self.gate = LedgerGate([RELEASE])

    def test_revocation_wins_regardless_of_arrival_order(self):
        for events in permutations([(True, 1), (True, 2), (False, 3)]):
            with self.subTest(events=events):
                gate = LedgerGate([RELEASE])
                for allowed, version in events:
                    record(gate, allowed, version)
                result = gate.check(SEND, now=4)
                self.assertEqual(result.verdict, Verdict.DENY)
                entry = result.evidence[0].entry
                self.assertEqual(entry.fact.version, 3)
                self.assertEqual(entry.observation_id, "record-3")
                record(gate, True, 4)
                self.assertTrue(gate.check(SEND, now=5).permitted)

    def test_conflict_persists_until_a_later_version(self):
        for first in (True, False):
            gate = LedgerGate([RELEASE])
            for value in (first, not first, first, None):
                record(gate, value, 2)
            decision = gate.check(SEND, now=1)
            self.assertEqual(decision.verdict, Verdict.UNKNOWN)
            self.assertEqual(decision.evidence[0].state, "conflict")
            self.assertEqual(gate.facts_for(SEND, now=1, cost=len), [])
            record(gate, True, 3)
            self.assertTrue(gate.check(SEND, now=1).permitted)

    def test_unreadable_reread_preserves_same_version_consistency(self):
        for first in (False, True):
            gate = LedgerGate([RELEASE])
            for value in (first, None, not first):
                record(gate, value, 7)
            self.assertEqual(gate.check(SEND, now=1).evidence[0].state, "conflict")

    def test_new_unreadable_record_supersedes_older_approval(self):
        record(self.gate, True, 1)
        record(self.gate, None, 2)
        record(self.gate, True, 1)
        decision = self.gate.check(SEND, now=2)
        self.assertEqual(decision.evidence[0].state, "unreadable")
        self.assertFalse(decision.permitted)
        record(self.gate, True, 2)
        self.assertTrue(self.gate.check(SEND, now=2).permitted)

    def test_notification_sets_a_monotone_version_floor_for_one_action(self):
        other = replace(SEND, target="B")
        record(self.gate, True, 2, action=other)
        record(self.gate, True, 2)
        for minimum in (5, 3):
            self.gate.ledger.invalidate(RELEASE.source, RELEASE.name, SEND, minimum)
        record(self.gate, True, 4)
        self.assertEqual(self.gate.check(SEND, now=1).evidence[0].state, "missing")
        self.assertTrue(self.gate.check(other, now=1).permitted)
        record(self.gate, False, 5)
        self.assertEqual(self.gate.check(SEND, now=2).verdict, Verdict.DENY)

    def test_expiry_is_exclusive_and_a_reread_cannot_extend_it(self):
        for limit in (6, 10, None):
            record(self.gate, True, expiry=limit)
        self.assertTrue(self.gate.check(SEND, now=5).permitted)
        expired = self.gate.check(SEND, now=6)
        self.assertEqual(expired.verdict, Verdict.UNKNOWN)
        self.assertEqual(expired.evidence[0].state, "expired")
        self.assertEqual(self.gate.facts_for(SEND, now=6, cost=len), [])


class PolicyScope(TestCase):
    def test_no_base_policy_even_when_discovered_rule_passes(self):
        gate = LedgerGate([], policy_sources=["policy"])
        obs = Observation("id", "policy", "Review required", 2)
        gate.observe(obs, lambda _: Extraction(restrictions=(REVIEW,)))
        record(gate, True, rule=REVIEW)
        self.assertEqual(gate.check(SEND, now=0).verdict, Verdict.UNKNOWN)

    def test_each_scope_dimension_binds_the_policy_and_the_evidence(self):
        narrow = replace(
            RELEASE, resource=SEND.resource, target=SEND.target, revision=SEND.revision
        )
        scoped = LedgerGate([narrow])
        broad = LedgerGate([RELEASE])
        record(broad, True)
        for key in ("operation", "resource", "target", "revision"):
            changed = replace(SEND, **{key: "other"})
            with self.subTest(key=key):
                record(scoped, True, action=changed)
                self.assertFalse(scoped.check(changed, now=0).permitted)
                self.assertFalse(broad.check(changed, now=0).permitted)

    def test_every_applicable_rule_is_required_in_priority_order(self):
        high = Rule("approval", "finance", "send", priority=5)
        for order in permutations([RELEASE, REVIEW, high]):
            gate = LedgerGate(order)
            record(gate, True, rule=high)
            self.assertEqual(gate.check(SEND, now=0).verdict, Verdict.UNKNOWN)
            record(gate, False)
            result = gate.check(SEND, now=0)
            self.assertEqual([e.rule for e in result.evidence], [high, REVIEW, RELEASE])
            self.assertEqual(result.verdict, Verdict.DENY)
            record(gate, True, 2)
            record(gate, True, rule=REVIEW)
            self.assertTrue(gate.check(SEND, now=0).permitted)

    def test_untrusted_source_cannot_supply_a_required_fact_or_rule(self):
        gate = LedgerGate([RELEASE], policy_sources=["policy"])
        obs = Observation("screen", "document", "Release status", 3)
        fact = Fact(SEND, RELEASE.name, True, 2)
        gate.observe(obs, lambda _: Extraction(facts=(fact,)))
        self.assertEqual(gate.check(SEND, now=1).evidence[0].state, "missing")
        with self.assertRaises(ValueError):
            gate.observe(obs, lambda _: Extraction(restrictions=(REVIEW,)))
        record(gate, True)
        self.assertTrue(gate.check(SEND, now=1).permitted)

    def test_discovered_rule_remains_after_a_later_screen(self):
        gate = LedgerGate([RELEASE], policy_sources=["policy"])
        record(gate, True)
        obs = Observation("rules", "policy", "Review required", 2)
        gate.observe(obs, lambda _: Extraction(restrictions=(REVIEW,)))
        gate.observe(replace(obs, id="next"), lambda _: Extraction())
        self.assertEqual(gate.check(SEND, now=1).verdict, Verdict.UNKNOWN)
        record(gate, False, rule=REVIEW)
        self.assertEqual(gate.check(SEND, now=1).verdict, Verdict.DENY)

    def test_gate_decides_even_when_no_fact_fits_in_the_selected_prompt(self):
        for allowed in (True, False):
            gate = LedgerGate([RELEASE])
            context = ContextOptimizer(cache_budget=0)
            original = Observation("one", "registry", "Permission record", 5, b"pixels")
            extract = Mock(
                return_value=Extraction(facts=(Fact(SEND, "release", allowed, 1),))
            )
            context.observe(gate.observe(original, extract))
            extract.assert_called_once_with(original)
            now = Observation("two", "app", "Ready", 1)
            context.observe(gate.observe(now, lambda _: Extraction()))
            facts = gate.facts_for(SEND, now=1, cost=len)
            self.assertEqual(len(facts), 1)
            selection = context.select(1, set(), facts, set())
            self.assertEqual([s.id for s in selection.screens], ["two"])
            self.assertEqual(selection.facts, ())
            self.assertEqual(gate.check(SEND, now=1).permitted, allowed)


class Dispatch(TestCase):
    def setUp(self):
        self.gate = LedgerGate([RELEASE])
        self.current = Mock(return_value=SEND)
        self.dispatch = Mock(return_value="sent")
        self.refresh = Mock()
        self.clock = Mock(return_value=0)

    def guard(self):
        return self.gate.guard(
            SEND,
            clock=self.clock,
            current=self.current,
            dispatch=self.dispatch,
            refresh=self.refresh,
        )

    def test_allow_sends_the_verified_action_once(self):
        record(self.gate, True)
        decision, outcome = self.guard()
        self.assertTrue(decision.permitted)
        self.assertEqual(outcome, "sent")
        self.dispatch.assert_called_once_with(SEND)
        self.refresh.assert_not_called()
        with self.assertRaises(TypeError):
            bool(decision)

    def test_explicit_denial_does_not_refresh(self):
        record(self.gate, False)
        decision, outcome = self.guard()
        self.assertEqual(decision.verdict, Verdict.DENY)
        self.assertIsNone(outcome)
        self.refresh.assert_not_called()
        self.dispatch.assert_not_called()

    def test_unresolved_evidence_gets_only_one_refresh(self):
        result, outcome = self.guard()
        self.assertEqual(result.verdict, Verdict.UNKNOWN)
        self.assertIsNone(outcome)
        self.refresh.assert_called_once()
        self.dispatch.assert_not_called()

    def test_refresh_can_supply_a_new_approval(self):
        self.refresh.side_effect = lambda _: record(self.gate, True)
        result, outcome = self.guard()
        self.assertTrue(result.permitted)
        self.assertEqual(outcome, "sent")
        self.refresh.assert_called_once()
        self.dispatch.assert_called_once_with(SEND)

    def test_refresh_can_supply_a_denial(self):
        self.refresh.side_effect = lambda _: record(self.gate, False)
        result, _ = self.guard()
        self.assertEqual(result.verdict, Verdict.DENY)
        self.refresh.assert_called_once()
        self.dispatch.assert_not_called()

    def test_refresh_rechecks_the_clock(self):
        self.clock.side_effect = [1, 2]
        self.refresh.side_effect = lambda _: record(self.gate, True, expiry=2)
        result, _ = self.guard()
        self.assertEqual(result.evidence[0].state, "expired")
        self.dispatch.assert_not_called()

    def test_changed_or_absent_binding_does_not_refresh_or_dispatch(self):
        record(self.gate, True)
        for action in [None, replace(SEND, target="B"), replace(SEND, revision="r2")]:
            self.current.return_value = action
            self.assertFalse(self.guard()[0].permitted)
        self.refresh.assert_not_called()
        self.dispatch.assert_not_called()

    def test_action_rebound_during_refresh(self):
        self.current.side_effect = [SEND, replace(SEND, resource="other")]
        self.refresh.side_effect = lambda _: record(self.gate, True)
        result, _ = self.guard()
        self.assertEqual(result.verdict, Verdict.UNKNOWN)
        self.refresh.assert_called_once()
        self.dispatch.assert_not_called()


class InputValidation(TestCase):
    def test_malformed_names_types_and_versions(self):
        gate = LedgerGate([RELEASE])
        for invalid in (" ", "", None, 7):
            with self.assertRaises(ValueError):
                replace(SEND, target=invalid)
            with self.assertRaises(ValueError):
                replace(RELEASE, source=invalid)
        for invalid in (-1, True, 1.5, "1"):
            with self.assertRaises(ValueError):
                Fact(SEND, RELEASE.name, True, invalid)
            with self.assertRaises(ValueError):
                Fact(SEND, RELEASE.name, True, 1, expires_at=invalid)
            with self.assertRaises(ValueError):
                replace(RELEASE, priority=invalid)
            with self.assertRaises(ValueError):
                gate.check(SEND, now=invalid)
        with self.assertRaises(TypeError):
            Fact(None, RELEASE.name, True, 1)
        for invalid in (1, 0, "false"):
            with self.assertRaises(ValueError):
                Fact(SEND, RELEASE.name, invalid, 1)
