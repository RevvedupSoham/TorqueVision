import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException

from app import compare, decode, model
from train import examples


class PipelineTests(unittest.TestCase):
    photo = Path(__file__).with_name("static").joinpath("r8.webp").read_bytes()

    def test_paired_ranking(self):
        first, second = compare(self.photo, "0.1,0.2,0.3,0.4;0.6,0.7,0.8,0.9")
        self.assertAlmostEqual(first["top"][0][1], first["original_leader_score"])
        for row in (first, second):
            scores = [v for _, v in row["top"]]
            self.assertEqual(len(scores), 3)
            self.assertEqual(scores, sorted(scores, reverse=True))
            self.assertTrue(0 < sum(scores) <= 1.00001)
            self.assertLessEqual(row["original_leader_score"], scores[0])

    def test_bad_inputs(self):
        with self.assertRaises(HTTPException):
            decode(b"invalid image")
        for boxes in ("1,0,0,1", "0,0,2,1", "0,nan,1,1", "bad"):
            with self.assertRaises(HTTPException):
                compare(self.photo, boxes)

    def test_split_leakage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"a").write_bytes(self.photo)
            (root/"b").write_bytes(self.photo)
            csv = root/"examples.csv"
            label = model.config.id2label[0]
            for car, reason in (("a", "vehicle_id"), ("b", "Duplicate")):
                csv.write_text("image,label,badge,vehicle_id,split\n"
                               f'a,"{label}","1,1,2,2",a,train\n'
                               f'b,"{label}","1,1,2,2",{car},val\n', encoding="utf-8")
                with self.assertRaisesRegex(ValueError, reason):
                    examples(csv)
