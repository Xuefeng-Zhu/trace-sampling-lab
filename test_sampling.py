import subprocess
import sys
import unittest
from pathlib import Path

from sampling import Call, load, metrics, neighbors, select

HERE = Path(__file__).resolve().parent
chat = Call("model", 10, False)
error = Call("tool", 1, True)
slow = Call("tool", 90, False)


class SamplingTest(unittest.TestCase):
    def test_report(self):
        output = subprocess.check_output([sys.executable, "-B", str(HERE / "sampling.py")], text=True)
        self.assertEqual(output, (HERE / "results.csv").read_text())

    def test_equal_budgets(self):
        rows = load("m4")
        baseline, priority = select(rows)
        for sample in (baseline, priority):
            self.assertEqual(len(sample), 132)
            self.assertEqual(sum(rows[i].kind == "tool" for i in sample), 64)
        self.assertEqual(metrics(rows, baseline), (9, 0, 91.44))
        self.assertEqual(metrics(rows, priority), (35, 35, 74.99))
        self.assertIn(71, baseline)  # Call numbers in the article start at 1.
        self.assertNotIn(73, baseline)
        self.assertTrue({72, 73, 74} <= priority)

    def test_shared_neighbors_are_counted_once(self):
        rows = [chat, error, error, chat, slow]
        self.assertEqual(neighbors(rows), {1: {0, 3}, 2: {0, 3}})
        self.assertEqual(select(rows, 2, 2)[1], {0, 1, 2, 3})

    def test_edges_do_not_wrap(self):
        rows = [error, chat, error]
        self.assertEqual(metrics(rows, select(rows, 2, 1)[1]), (2, 0, 100.0))

    def test_insufficient_space(self):
        for tools, models in ((0, 2), (1, 1), (2, 2)):
            with self.assertRaises(ValueError):
                select([chat, error, chat], tools, models)

    def test_tool_only_and_duration_ties(self):
        rows = [slow, slow, error]
        a, b = select(rows, 2, 0)
        self.assertEqual((a, b), ({0, 1}, {0, 2}))
        self.assertEqual(metrics(rows, b), (1, None, 50.28))


if __name__ == "__main__":
    unittest.main()
