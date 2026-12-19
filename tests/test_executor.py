"""Algorithm 1 through the same entry point an application can call."""

from unittest import TestCase

from ledgergate import (
    Action,
    Executor,
    Extraction,
    Fact,
    Observation,
    Rule,
    Session,
    Verdict,
)


class ExecutorTests(TestCase):
    def setUp(self):
        self.request = Action("send", "report", "Ash", "7")
        self.bound = self.request
        self.clock = 1
        self.outbox = []
        self.session = Session(
            [Rule("release", "matrix", "send")],
            extract=lambda view: Extraction(
                {"id": view.text},
                facts=(Fact(self.request, "release", True, 1),)
                if view.source == "matrix"
                else (),
            ),
            cache_budget=3,
            token_cost=len,
        )
        self.agent = Executor(self.session, clock=lambda: self.clock)
        self.agent.begin("share", "sent")

    def step(self, **changes):
        options = dict(
            budget=2,
            current=lambda: self.bound,
            propose=lambda s: self.request,
            dispatch=lambda action: self.outbox.append(action) or "sent",
        )
        return self.agent.step(
            Observation("draft", "mail", "Draft", 1), **(options | changes)
        )

    def approve(self, _=None):
        self.session.observe(Observation("source", "matrix", "Allowed", 1))

    def test_refresh_then_feedback(self):
        result = self.step(refresh=self.approve)
        self.assertTrue(result.dispatched)
        self.assertEqual(self.outbox, [self.request])
        self.assertTrue(self.session.optimizer.record.complete)
        self.assertEqual(self.session.optimizer.record.revisits, 1)
        with self.assertRaises(RuntimeError):
            self.step()

    def test_rebound_during_read(self):
        def refresh(_):
            self.approve()
            self.bound = Action("send", "report", "Birch", "7")

        self.assertEqual(self.step(refresh=refresh).decision.verdict, Verdict.UNKNOWN)
        self.assertEqual(self.outbox, [])

    def test_held_for_input(self):
        self.approve()
        result = self.step(
            required={"missing"}, propose=lambda _: self.fail("premature proposal")
        )
        self.assertEqual(result.selection.missing, {"missing"})
        self.assertIsNone(result.decision)
        self.assertFalse(result.dispatched)

    def test_missing_input_and_a_known_denial(self):
        self.session.gate.ledger.record(
            "matrix", "ref", Fact(self.request, "release", False, 2)
        )
        result = self.step(
            required={"ref"}, refresh=lambda _: self.fail("needless retry")
        )
        self.assertEqual(result.decision.verdict, Verdict.DENY)
        self.assertFalse(result.dispatched)

    def test_incorrect_effect_and_release(self):
        self.approve()
        result = self.step(release=["source"], dispatch=lambda _: "failed")
        self.assertTrue(result.dispatched)
        self.assertFalse(self.session.optimizer.record.complete)
        self.assertNotIn("source", self.session.optimizer.cached_ids)
        self.assertTrue(result.decision.permitted)

    def test_other_target_with_a_valid_release(self):
        self.approve()
        self.bound = Action("send", "report", "Birch", "7")
        self.assertEqual(self.step().decision.reason, "action changed")
        self.assertFalse(self.outbox)
