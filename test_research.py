import unittest
from badge_study import validate
from build_report import generate, HOME
from pilot import select


class ResearchTests(unittest.TestCase):
    def test_saved_report(self):
        self.assertEqual(generate(), (HOME/"static"/"results.html").read_text(encoding="utf-8"))

    def test_sampling(self):
        labels = list(range(196))*4
        ids = select(labels)
        self.assertEqual(ids, select(labels))
        self.assertEqual(len(set(ids)), 392)
        self.assertTrue(all(sum(labels[i] == label for i in ids) == 2 for label in range(196)))

    def test_masks(self):
        validate((1, 2, 5, 6), (5, 2, 9, 6), 10, 10)
        for box in ((2, 2, 6, 6), (5, 2, 9, 7), (7, 2, 11, 6)):
            with self.assertRaises(ValueError):
                validate((1, 2, 5, 6), box, 10, 10)
