"""Event, boundary, drift and report checks. No model or network required."""

import json
import unittest
from pathlib import Path

from replay import (
    DAY,
    LONG,
    MIN,
    SPLIT,
    START,
    Episode,
    build,
    checked,
    parse,
    score,
    trigger,
    window,
)


def event(t, machine, op, platform="a"):
    return [str(int(t * MIN)), str(machine), str(op), platform, "", ""]


class Logic(unittest.TestCase):
    def test_repeat_and_updates(self):
        rows = [event(t, 1, k) for t, k in [(0, 0), (2, 2), (3, 1), (4, 0), (9, 1)]]
        self.assertEqual(
            parse(rows), ([Episode(3 * MIN, 4 * MIN), Episode(9 * MIN)], 1)
        )

    def test_wrong_sequence_stops_publish(self):
        for rows in [
            [event(0, 1, 1)],
            [event(0, 1, 0)] * 2,
            [event(1, 1, 0), event(0, 1, 1)],
            [event(3, 1, 2)],
            [event(1, 1, 0), event(2, 1, 1, "x")],
            [event(0, 1, 7)],
            [[]],
        ]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                parse(rows)

    def test_simultaneous_return_wins(self):
        self.assertIsNone(trigger(Episode(0, 20 * MIN), 20, True))
        self.assertEqual(trigger(Episode(0, 20 * MIN + 1), 20, True), 20 * MIN)

    def test_burst_and_new_group(self):
        rows = [event(0, i, 0) for i in range(20)]
        rows += [event(1, i, 1) for i in range(9)]
        rows += [event(4, 9, 1)] + [event(10, i, 1) for i in range(10, 20)]
        cases, _ = parse(rows)
        self.assertEqual(cases[0].burst, 4 * MIN)
        self.assertTrue(all(c.burst >= c.start for c in cases))
        self.assertEqual(score(cases, 20, True)["reviews"], 2)
        self.assertEqual(score(cases, 20, False)["reviews"], 20)

    def test_burst_requires_still_absent(self):
        rows = [event(0, i, 0) for i in range(10)] + [event(1, i, 1) for i in range(9)]
        for extension in [[event(2, 1, 0), event(3, 9, 1)], [event(6, 9, 1)]]:
            cases, _ = parse(rows + extension)
            self.assertEqual(score(cases, 20, True)["overrides"], 0)

    def test_platform_isolation(self):
        rows = [event(0, i, 0, str(i % 2)) for i in range(10)] + [
            event(1, i, 1, str(i % 2)) for i in range(10)
        ]
        cases, _ = parse(rows)
        self.assertEqual(score(cases, 20, True)["overrides"], 0)

    def test_group_duration_capped(self):
        rows = [event(0, i, 0) for i in range(200)] + [
            event(1 + i // 10, i, 1) for i in range(200)
        ]
        cases, _ = parse(rows)
        self.assertEqual(score(cases, 20, True)["groups"], 2)

    def test_right_censoring_and_missing_return(self):
        result = window(
            [
                Episode(START),
                Episode(SPLIT - LONG - 1),
                Episode(SPLIT - LONG),
                Episode(SPLIT),
            ],
            START,
            SPLIT,
        )
        self.assertEqual(result["excluded"], 1)
        self.assertEqual(result["policies"]["20g"]["onTime"], 2)
        self.assertEqual(result["policies"]["30g"]["onTime"], 0)

    def test_future_cannot_advance_notification(self):
        for back in [21 * MIN, 360 * MIN, 400 * MIN, None]:
            self.assertEqual(trigger(Episode(0, back), 20, True), 20 * MIN)
        self.assertEqual(score([Episode(0, 360 * MIN)], 20, True)["long"], 0)

    def test_cross_day_counts_once(self):
        cases = [
            Episode(START + DAY - 1, None, START + DAY, 3),
            Episode(START + DAY, None, START + DAY, 3),
        ]
        w = window(cases, START, SPLIT)
        self.assertEqual(sum(row["policies"]["20g"]["reviews"] for row in w["days"]), 1)

    def test_changed_input(self):
        with self.assertRaises(ValueError):
            checked(b"wrong file")

    def test_report_reconciles(self):
        r = json.loads(Path("docs/replay.json").read_text())
        self.assertEqual(
            r["removals"],
            sum(
                r[v]["excluded"] + r[v]["policies"]["0"]["sent"]
                for v in ("first", "later")
            ),
        )
        for v in ("first", "later"):
            for p, metrics in r[v]["policies"].items():
                for k, total in metrics.items():
                    self.assertEqual(
                        total, sum(d["policies"][p][k] for d in r[v]["days"])
                    )
                self.assertEqual(
                    metrics["reviews"],
                    metrics["sent"] - metrics["overrides"] + metrics["groups"],
                )
                self.assertLessEqual(metrics["onTime"], metrics["long"])
                self.assertLessEqual(metrics["fastLong"], metrics["onTime"])
        self.assertEqual(r["later"]["policies"]["20g"]["reviews"], 1601)

    @unittest.skipUnless(
        Path("machine_events.csv.gz").is_file(), "fetch trace for integration check"
    )
    def test_full_replay(self):
        self.assertEqual(
            build(Path("machine_events.csv.gz").read_bytes()),
            json.loads(Path("docs/replay.json").read_text()),
        )
