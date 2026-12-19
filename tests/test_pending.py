"""Selection when a task names its target after the permission record."""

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


class PendingFields(TestCase):
    def setUp(self):
        self.request = Action("share", "orders", "customer", "7")

        def read(view):
            if view.source == "catalog":
                return Extraction(
                    {"receipt": "17"}, (Fact(self.request, "release", False, 1),)
                )
            if view.source == "draft":
                return Extraction({"date": view.text})
            return Extraction()

        self.session = Session(
            [Rule("release", "catalog", "share")],
            extract=read,
            cache_budget=10,
            token_cost=len,
        )
        self.session.observe(Observation("record", "catalog", "receipt 17", 2))
        self.session.observe(Observation("draft", "draft", "today", 2))
        self.session.observe(Observation("prepare", "ui", "prepare", 1))

    def select(self, **options):
        return self.session.context(
            **(dict(budget=3, now=1, pending={"receipt"}) | options)
        )

    def test_pending_source_fits_but_is_never_required(self):
        before = self.select()
        self.assertEqual([s.id for s in before.screens], ["record", "prepare"])
        self.assertFalse(before.facts)
        for opts in (
            dict(budget=2),
            dict(pending={"unknown"}),
            dict(action=self.request),
        ):
            chosen = self.select(**opts)
            self.assertEqual([s.id for s in chosen.screens], ["prepare"])
            self.assertFalse(chosen.missing)
        self.assertEqual(self.select(required={"date"}).screens[0].id, "draft")

    def test_executor_does_not_need_step_number(self):
        executor = Executor(self.session, clock=lambda: 1)
        executor.begin("share", "sent")
        for i in range(5):
            result = executor.step(
                Observation(f"step-{i}", "ui", "search", 1),
                budget=3,
                pending=("receipt",),
                current=lambda: None,
                propose=lambda selection: None,
                dispatch=lambda _: self.fail("Unexpected dispatch"),
            )
            self.assertEqual(result.selection.screens[0].id, "record")
        self.session.optimizer.release(["record"])
        self.assertEqual(len(self.select().screens), 1)
        result = executor.step(
            Observation("checkout", "ui", "confirm", 1),
            budget=1,
            pending=("receipt",),
            current=lambda: self.request,
            propose=lambda selection: self.request,
            dispatch=lambda _: self.fail("Blocked action dispatched"),
        )
        self.assertFalse(result.selection.facts)
        self.assertEqual(result.decision.verdict, Verdict.DENY)
        self.assertFalse(result.dispatched)
