import json
import unittest
from copy import deepcopy
from pathlib import Path

from briefing import daily_load, review_volume, validate, verify


class Brief(unittest.TestCase):
    def test_decline_missing_or_mismatched_calls(self):
        call = dict(name="review_volume", args={}, result=review_volume())
        self.assertEqual(validate(0, [call])["state"], "verified")
        for calls in [
            [],
            [call, call],
            [dict(call, args={"day": 26})],
            [dict(call, result={"line": "approve"})],
        ]:
            self.assertEqual(validate(0, calls)["state"], "manual")

    def test_day_outside_window(self):
        for day in [True, 14, 30, -1, 18.2, "19"]:
            self.assertIn("error", daily_load(day))

    def test_scorecard_and_evidence_must_match(self):
        published = json.loads(Path("docs/agent.json").read_text())
        verify(published)
        copy = deepcopy(published)
        copy["input"] = "bad"
        with self.assertRaises(ValueError):
            verify(copy)
        copy = deepcopy(published)
        copy["routes"][0]["line"] = "approve"
        with self.assertRaises(ValueError):
            verify(copy)
