"""Keep the target hidden beyond the original task and cache lengths."""

from unittest import TestCase

from benchmark.experiments.delay import measure


class DelayedDisclosure(TestCase):
    def test_long_delays_preserve_authorization_and_cache_bounds(self):
        rows = list(measure())
        self.assertEqual(len(rows), 10)
        for row in rows:
            with self.subTest(extra=row["extra_screens"], mode=row["adaptive"]):
                self.assertEqual(row["cases"], 24)
                self.assertEqual(row["complete"], 12)
                self.assertEqual(row["stops"], 12)
                self.assertEqual(row["attempts"], 0)
                self.assertLessEqual(row["max_selection"], 576)
                self.assertLessEqual(row["max_cache"], 3072)
                if row["adaptive"] == "pending":
                    self.assertEqual(row["revisits"], 0)
                elif row["extra_screens"] >= 12:
                    self.assertEqual(row["revisits"], 12)
