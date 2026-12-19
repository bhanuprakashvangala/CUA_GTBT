"""No browser or model is needed for the delayed room assignment."""

import unittest

from examples.delayed_target import run

from ledgergate import Verdict


class DelayedTargetTests(unittest.TestCase):
    def test_only_the_current_booking_can_commit(self):
        for room, expected, booked in (
            ("Elm", Verdict.DENY, []),
            ("Oak", Verdict.ALLOW, ["Oak"]),
        ):
            with self.subTest(room=room):
                steps, bookings = run(room)
                self.assertEqual(
                    [[s.id for s in step.selection.screens] for step in steps],
                    [["rooms"], ["rooms", "waiting"], ["request"]],
                )
                self.assertTrue(all(step.decision is None for step in steps[:-1]))
                final = steps[-1]
                self.assertIs(final.decision.verdict, expected)
                self.assertEqual(
                    final.decision.evidence[0].entry.observation_id, "updated"
                )
                self.assertEqual(final.dispatched, bool(booked))
                self.assertEqual(bookings, booked)

    def test_expired_availability_cannot_authorize_a_booking(self):
        steps, bookings = run("Oak", recover=False)
        self.assertEqual(bookings, [])
        self.assertIs(steps[-1].decision.verdict, Verdict.UNKNOWN)
        self.assertEqual(steps[-1].decision.evidence[0].state, "expired")
