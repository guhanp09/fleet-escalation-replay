"""A machine-event replay and a proposed escalation protocol. Uses only the standard library."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = "https://storage.googleapis.com/storage/v1/b/clusterdata-2011-2/o/machine_events%2Fpart-00000-of-00001.csv.gz"
GENERATION = "1416266798786000"
SHA = "fc44b8d2b33a96a261382488789855be7a0ce338888c99930ff45cb592249664"
MIN = 60_000_000
START = 10 * MIN
DAY = 1440 * MIN
LONG = 360 * MIN
END = START + 29 * DAY
SPLIT = START + 14 * DAY
POLICIES = [
    (0, False),
    (10, False),
    (15, False),
    (20, False),
    (20, True),
    (30, True),
    (60, True),
]
OPTIONS = [str(wait) + ("g" if guard else "") for wait, guard in POLICIES]


def checked(blob: bytes) -> bytes:
    if hashlib.sha256(blob).hexdigest() != SHA:
        raise ValueError("Trace checksum mismatch. Keeping the previous report.")
    return blob


def pull() -> bytes:
    """Read an immutable public Cloud Storage generation. No billing project or account."""

    def request(query: str) -> bytes:
        with urllib.request.urlopen(
            SOURCE + "?generation=" + GENERATION + query, timeout=30
        ) as response:
            return response.read(400_000)

    meta = json.loads(request("&fields=generation,size"))
    if meta["generation"] != GENERATION or int(meta["size"]) != 347211:
        raise ValueError("Unexpected Cloud Storage object metadata")
    return checked(request("&alt=media"))


@dataclass
class Episode:
    start: int
    back: int | None = None
    burst: int | None = None
    group: int | None = None


def parse(rows):
    """Walk the stream once. Only observed events may set a burst trigger."""
    active = {}
    open_cases = {}
    recent = defaultdict(dict)
    episodes = []
    seen = set()
    last = -1
    cohort = 0
    batch = {}
    for row in rows:
        if len(row) != 6:
            raise ValueError("Expected six columns")
        stamp, machine, op, platform, cpu, mem = row
        t = int(stamp)
        if t < last or t < 0 or not machine or not platform:
            raise ValueError("Check timestamp, order and source keys")
        last = t
        seen.add(machine)
        if op == "0":
            if machine in active:
                raise ValueError("ADD while already present")
            if machine in open_cases:
                previous, case = open_cases.pop(machine)
                case.back = t
                recent[previous].pop(machine, None)
            active[machine] = platform
        elif op == "1":
            if machine not in active or active.pop(machine) != platform:
                raise ValueError("REMOVE without matching platform membership")
            case = Episode(t)
            open_cases[machine] = (platform, case)
            episodes.append(case)
            window = recent[platform]
            for key in list(window):
                if t - window[key].start >= 5 * MIN:
                    del window[key]
            window[machine] = case
            if len(window) >= 10:
                # Flag every still-absent member in (now - 5 min, now] once.
                # Fork a new review if idle for 5 minutes or open for 15.
                if (
                    platform not in batch
                    or t - batch[platform][1] >= 5 * MIN
                    or t - batch[platform][0] >= 15 * MIN
                ):
                    cohort += 1
                    batch[platform] = [t, t, cohort]
                batch[platform][1] = t
                for item in window.values():
                    if item.burst is None:
                        item.burst, item.group = t, batch[platform][2]
        elif op == "2":
            if machine not in active:
                raise ValueError("UPDATE before ADD")
            active[machine] = platform
        else:
            raise ValueError("Unrecognised machine event")
    return episodes, len(seen)


def trigger(case, wait, guard):
    when = case.start + wait * MIN
    if guard and case.burst is not None:
        when = min(when, case.burst)
    # At the exact boundary the recorded return cancels the notification.
    return when if case.back is None or case.back > when else None


def score(cases, wait, guard, already=None):
    groups = set() if already is None else already
    previous = len(groups)
    sent = early = prolonged = within = rapid = 0
    for case in cases:
        long = case.back is None or case.back - case.start > LONG
        prolonged += long
        when = trigger(case, wait, guard)
        if when is None:
            continue
        sent += 1
        within += long and when - case.start <= 20 * MIN
        rapid += long and when - case.start <= 5 * MIN
        if when < case.start + wait * MIN:
            early += 1
            groups.add(case.group)
    grouped = len(groups) - previous
    return dict(
        sent=sent,
        reviews=sent - early + grouped,
        groups=grouped,
        long=prolonged,
        onTime=within,
        fastLong=rapid,
        overrides=early,
    )


def window(episodes, start, end):
    eligible = [c for c in episodes if start <= c.start < end - LONG]
    days = []
    allocated = {k: set() for k in OPTIONS}
    for t in range(start, end, DAY):
        part = [c for c in eligible if t <= c.start < t + DAY]
        day = {
            key: score(part, *policy, already=allocated[key])
            for key, policy in zip(OPTIONS, POLICIES)
        }
        days.append(dict(day=(t - START) // DAY + 1, policies=day))
    return dict(
        excluded=sum(end - LONG <= c.start < end for c in episodes),
        policies={k: score(eligible, *p) for k, p in zip(OPTIONS, POLICIES)},
        days=days,
    )


def build(blob):
    with gzip.open(io.BytesIO(checked(blob)), "rt", encoding="ascii") as f:
        rows = list(csv.reader(f))
    cases, machines = parse(rows)
    if (
        not cases
        or min(c.start for c in cases) < START
        or any(int(r[0]) >= END for r in rows)
    ):
        raise ValueError("Unexpected trace boundaries")
    return dict(
        events=len(rows),
        machines=machines,
        removals=len(cases),
        openAtEnd=sum(c.back is None for c in cases),
        source=dict(generation=GENERATION, sha256=SHA, url=SOURCE),
        first=window(cases, START, SPLIT),
        later=window(cases, SPLIT, END),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fetch", action="store_true", help="Read Google's public Cloud Storage object"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Compare a fresh report with the checked-in one",
    )
    args = parser.parse_args()
    archive = ROOT / "machine_events.csv.gz"
    if args.fetch:
        archive.write_bytes(pull())
    report = build(archive.read_bytes())
    target = ROOT / "docs/replay.json"
    if args.verify:
        if json.loads(target.read_text()) != report:
            raise SystemExit("Replay changed. Inspect before publishing.")
    else:
        target.write_text(json.dumps(report, indent=2) + "\n")
    for w in ("first", "later"):
        print(w, "excluded", report[w]["excluded"])
        for p, v in report[w]["policies"].items():
            print(p, v)


if __name__ == "__main__":
    main()
