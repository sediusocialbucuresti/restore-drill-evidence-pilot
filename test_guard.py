import copy
import json
from pathlib import Path
import unittest
from guard import assess


class ProtectionTests(unittest.TestCase):
    def setUp(self):
        rows = json.loads(Path(__file__).with_name("results.json").read_text())["rows"]
        self.packet = next(r["packet"] for r in rows if r["scenario"] == "complete")

    def test_conflicting_duplicates_in_either_order_hold(self):
        for first in (True, False):
            p = copy.deepcopy(self.packet)
            bad = dict(next(r for r in p["records"] if r["kind"] == "digest"), value="0" * 64)
            p["records"].insert(0 if first else len(p["records"]), bad)
            self.assertEqual(assess(p, 0, lambda *_: "VERIFIED")["action"], "HOLD")

    def test_unavailable_model_holds_complete_case(self):
        def offline(*_):
            raise ConnectionError
        self.assertEqual(assess(self.packet, 0, offline)["action"], "HOLD")

    def test_invalid_time_holds_even_if_model_would_approve(self):
        for invalid in (-1, True, float("nan"), "38"):
            p = copy.deepcopy(self.packet)
            next(r for r in p["records"] if r["kind"] == "elapsed")["value"] = invalid
            self.assertEqual(assess(p, 0, lambda *_: "VERIFIED")["action"], "HOLD")


if __name__ == "__main__":
    unittest.main()
