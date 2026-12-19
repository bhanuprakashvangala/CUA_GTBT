"""Cross-check the finite examples against independent counts and identities."""

from itertools import product
from unittest import TestCase

from paper.theory.check import bounds, check_reduction, coverage, retention, subsets, tokens


class DecisionSpace(TestCase):
    def test_enumerate_small_unrestricted_trees(self):
        for n, m, k, h in [(1, 1, 0, 1), (2, 2, 1, 3), (3, 2, 2, 2)]:
            techniques = [s for s in subsets(range(n)) if s]
            actions = range(m)
            context = list(subsets(range(k)))
            execution = list(product(techniques, actions))
            joint = list(product(execution, context))
            result = bounds(n, m, k, h)
            self.assertEqual(
                result.execution, sum(1 for _ in product(execution, repeat=h))
            )
            self.assertEqual(result.joint, sum(1 for _ in product(joint, repeat=h)))
            self.assertEqual(
                result.final_history_choices, len(list(subsets(range(h - 1))))
            )

    def test_paper_examples(self):
        self.assertEqual(bounds(3, 5, 3, 1), (35, 1, 280))
        self.assertEqual(bounds(3, 5, 3, 7), (64_339_296_875, 64, 280**7))


class FixedRetention(TestCase):
    def test_every_fixed_subset_and_permission_list(self):
        # Every target occurs exactly 2^(N-1) times among authorized requests.
        for n in range(1, 7):
            per_target = 2 ** (n - 1)
            for kept in subsets(range(n)):
                with self.subTest(n=n, kept=kept):
                    result = retention(n, kept)
                    self.assertEqual(result.authorized, n * per_target)
                    self.assertEqual(result.completed, len(kept) * per_target)
                    self.assertEqual(result.completed_with_revisit, result.authorized)
                    self.assertEqual(result.reads, (n - len(kept)) * 2**n)

    def test_ten_targets(self):
        self.assertEqual(retention(10, [0, 1, 2]), (5120, 1536, 5120, 7168))

    def test_nonuniform_queries_can_exceed_the_uniform_bound(self):
        # Both permission bits are fair, but target 0 is requested three times
        # as often. Only its record is kept. The safe completion rate is 3/4.
        queries = [
            (bits, j)
            for bits in product([0, 1], repeat=2)
            for j in (0, 0, 0, 1)
            if bits[j]
        ]
        self.assertEqual(sum(j == 0 and bits[0] for bits, j in queries), 6)
        self.assertEqual(len(queries), 8)


class TokenAccounting(TestCase):
    def test_screen_counts_and_strict_break_even(self):
        cached = [0] * 6 + [1]
        self.assertEqual(tokens(1, cached), (28, 18, 25, 15))
        self.assertEqual(tokens(1, cached, model_extractor=False), (28, 18, 18, 8))
        for delta in (-1, 0, 1):
            costs = tokens(10, cached, extra3=30 + delta, extra4=130 + delta)
            self.assertEqual(costs.b3 - costs.full, delta)
            self.assertEqual(costs.b4 - costs.full, delta)

    def test_reuse_and_revisit_are_different(self):
        cached = [0, 0, 1]
        same_step = tokens(100, cached)
        revisit = tokens(100, [0, 0, 0, 0])
        self.assertEqual(same_step.b4, 700)
        self.assertEqual(revisit.b4, 800)
        with self.assertRaises(ValueError):
            tokens(100, [1, 0])

    def test_closed_forms(self):
        for h in range(3, 15):
            cached = [t // 2 for t in range(h)]
            costs = tokens(11, cached, extra3=2 * h, extra4=3 * h)
            self.assertEqual(costs.full, 11 * h * (h + 1) // 2)
            self.assertEqual(costs.window, 11 * (3 * h - 3))
            self.assertEqual(costs.b3, 11 * (4 * h - 3) + 2 * h)
            self.assertEqual(costs.b4, 11 * (2 * h + sum(cached)) + 3 * h)


class OfflineCoverage(TestCase):
    def test_reduction_for_all_triples(self):
        items = list(product((1, 2, 3), (0, 1, 4)))
        for triple in product(items, repeat=3):
            check_reduction(triple)

    def test_shared_fields_count_once(self):
        observations = [(2, {"a", "b"}), (1, {"b"}), (2, {"b", "c"})]
        weights = {"a": 2, "b": 5, "c": 3}
        self.assertEqual(coverage(observations, weights, 3), 8)
        self.assertEqual(coverage(observations, weights, 4), 10)
