from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import argparse
import csv
import io
import random

from reference import invoke, query

UTC = timezone.utc


@dataclass(frozen=True)
class Event:
    uid: str
    start: int
    length: int
    title: str
    transparent: bool
    tentative: bool
    revision: int


def stamp(seconds):
    return datetime.fromtimestamp(seconds, UTC).strftime("%Y%m%dT%H%M%SZ")


def save(path, events):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Local//Gallery//EN", "NAME:Private gallery"]
    for evt in events:
        lines.extend(["BEGIN:VEVENT", "UID:" + evt.uid, "DTSTART:" + stamp(evt.start),
                      "SEQUENCE:" + str(evt.revision), "SUMMARY:" + evt.title.replace(",", r"\,")])
        if evt.length:
            lines.append(f"DURATION:PT{evt.length}S")
        if evt.transparent:
            lines.append("TRANSP:TRANSPARENT")
        if evt.tentative:
            lines.append("STATUS:TENTATIVE")
        lines.append("END:VEVENT")
    path.write_text("\n".join([*lines, "END:VCALENDAR", ""]))


def incoming(rng, index, begin, end):
    return Event(f"e-{index}", rng.randrange(begin - 3200, end + 1800),
                 rng.choice([0, rng.randrange(1, 7200), rng.randrange(60, 3000)]),
                 f'Desk, "Pass {index}"', not rng.randrange(7), not rng.randrange(4), rng.randrange(0, 4))


def edits(rng, events):
    changed = []
    for event in events:
        updated = replace(event, revision=rng.randrange(0, 4))
        op = rng.randrange(9)
        if op == 0:
            continue
        if op in (1, 2):
            updated = replace(updated, start=updated.start + rng.randrange(-5400, 7201))
        if op in (2, 3):
            updated = replace(updated, length=rng.randrange(10, 3600))
        if op == 4:
            updated = replace(updated, transparent=not updated.transparent)
        if op == 5:
            updated = replace(updated, tentative=not updated.tentative)
        if op == 6:
            updated = replace(updated, title=updated.title + " moved")
        changed.append(updated)
    rng.shuffle(changed)
    return changed


def visible(events, begin, end):
    return {e.uid: e for e in events if e.start < end and
            (e.start + e.length > begin if e.length else e.start >= begin)}


def expected_changes(old, new):
    counts = Counter()
    changes = {}
    for key in old.keys() | new.keys():
        a, b = old.get(key), new.get(key)
        if a is None:
            action = "entered"
        elif b is None:
            action = "left"
        else:
            counts["sequence_decreased"] += a.revision > b.revision
            counts["sequence_increased"] += a.revision < b.revision
            if a.start != b.start:
                action = "moved"
            elif a.length != b.length:
                action = "resized"
            elif replace(a, revision=b.revision) != b:
                action = "edited"
            else:
                action = "unchanged"
        counts[action] += 1
        if action != "unchanged":
            changes[key] = action
    return counts, changes


def coverage(events, begin, end, before, after, ignore):
    seconds = bytearray(end - begin)
    for event in events:
        if not event.length or event.transparent or (ignore and event.tentative):
            continue
        a = max(begin, event.start - before)
        b = min(end, event.start + event.length + after)
        for t in range(a - begin, b - begin):
            seconds[t] += 1
    return seconds


def check_effect(actual, before, after, begin):
    assert actual["before_seconds"] == sum(before)
    assert actual["after_seconds"] == sum(after)
    for label, src, dst in [("gained", before, after), ("lost", after, before)]:
        expected = bytearray(b and not a for a, b in zip(src, dst))
        assert actual[label + "_seconds"] == sum(expected)
        observed = bytearray(len(expected))
        previous = -1
        for period in actual[label]:
            a, b = (int(datetime.fromisoformat(period[key].replace("Z", "+00:00")).timestamp()) - begin
                    for key in ("start_utc", "end_utc"))
            assert previous < a < b <= len(expected) and period["seconds"] == b - a
            observed[a:b] = b"\1" * (b - a)
            previous = b
        assert expected == observed


def scenario(root, rng, clock, day, before, after, ignore):
    start = datetime.fromisoformat(day).replace(tzinfo=ZoneInfo(clock))
    end = start + timedelta(days=1)
    lo, hi = int(start.timestamp()), int(end.timestamp())
    old = [incoming(rng, i, lo, hi) for i in range(60)]
    new = edits(rng, old) + [incoming(rng, i, lo, hi) for i in range(60, 68)]
    reference = [incoming(rng, i, lo, hi) for i in range(70, 90)]
    paths = [root / f"{n}.ics" for n in ("draft", "revision", "reference")]
    for path, events in zip(paths, [old, new, reference]):
        save(path, events)
    args = ["changes", day, end.date(), *paths[:2], "--zone", clock, "--against", paths[2],
            "--before", before, "--after", after]
    if ignore:
        args.append("--ignore-tentative")
    report = query(*args)
    counts, changes = expected_changes(visible(old, lo, hi), visible(new, lo, hi))
    assert {item["uid"]: item["action"] for item in report["changes"]} == changes
    assert all(counts[key] == value for key, value in report["counts"].items())
    table = list(csv.DictReader(io.StringIO(invoke(*args, "--csv"))))
    assert {row["uid"]: row["action"] for row in table} == changes
    assert all(None not in row and None not in row.values() for row in table)
    anon = invoke(*args, "--times-only", "--json")
    assert "Private gallery" not in anon and "Pass" not in anon and "e-55" not in anon
    masks = [coverage(events, lo, hi, before * 60, after * 60, ignore) for events in [old, new, reference]]
    for name in ["reserved", "simultaneous", "against"]:
        def affected(now, other):
            if name == "reserved":
                return now > 0
            if name == "simultaneous":
                return now > 1
            return now > 0 and other > 0
        subsets = [bytearray(affected(a, b) for a, b in zip(mask, masks[2])) for mask in masks[:2]]
        check_effect(report["impact"][name], *subsets, lo)
    return len(changes), hi - lo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=47219)
    parser.add_argument("--rounds", type=int, default=1)
    options = parser.parse_args()
    rng = random.Random(options.seed)
    events = seconds = 0
    with TemporaryDirectory() as temp:
        for i in range(options.rounds):
            for spec in [
                ("UTC", "2026-03-04", 5, 10, False),
                ("Europe/Stockholm", "2026-03-29", 0, 0, False),
                ("America/New_York", "2026-11-01", 7, 0, True),
                ("Australia/Lord_Howe", "2026-04-05", 4, 9, False),
                ("Pacific/Apia", "2011-12-29", 0, 17, True),
            ]:
                n, count = scenario(Path(temp), rng, *spec)
                events += n
                seconds += count
        print(f"Calendar changes: {events} changed visits and three impacts over {seconds} elapsed seconds")


if __name__ == "__main__":
    main()
