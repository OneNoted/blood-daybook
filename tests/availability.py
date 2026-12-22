from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from itertools import combinations, groupby
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import argparse

from reference import query

UTC = timezone.utc
DAYS = [
    ("America/New_York", "2026-03-08"),
    ("America/New_York", "2026-11-01"),
    ("Europe/Stockholm", "2025-03-30"),
    ("Europe/Stockholm", "2025-10-26"),
    ("Australia/Lord_Howe", "2026-04-05"),
    ("Australia/Lord_Howe", "2026-10-04"),
    ("Pacific/Apia", "2011-12-29"),
    ("Asia/Kathmandu", "2026-06-07"),
    ("America/St_Johns", "2026-11-01"),
    ("UTC", "1969-12-31"),
]


def stamp(dt):
    return dt.strftime("%Y%m%dT%H%M%SZ")


def minutes(n):
    return timedelta(minutes=n)


def runs(mask):
    result = []
    offset = 0
    for value, items in groupby(mask):
        size = len(list(items))
        if value:
            result.append((offset, offset + size))
        offset += size
    return result


def numeric(start, timestamp):
    delta = datetime.fromisoformat(timestamp.replace("Z", "+00:00")) - start
    assert delta.total_seconds() % 60 == 0
    return int(delta.total_seconds() // 60)


def reported(start, view):
    values = []
    for item in view["ranges"]:
        a, b = (numeric(start, item[key]) for key in ["start_utc", "end_utc"])
        assert (b - a) * 60 == item["seconds"] > 0
        values.append((a, b))
    return values


def check_case(temp, rng, clock, label):
    zone = ZoneInfo(clock)
    first = date.fromisoformat(label)
    last = first + timedelta(days=3)
    start, end = [datetime.combine(day, time(), zone).astimezone(UTC) for day in (first, last)]
    size = int((end - start).total_seconds() // 60)
    before, after = rng.randrange(45), rng.randrange(60)
    minimum = rng.choice([15, 30, 45, 70, 90])
    ignore = rng.choice([False, True])
    args = [first, last, "--zone", clock, "--before", before, "--after", after]
    if ignore:
        args += ["--ignore-tentative"]
    active = [set() for _ in range(size)]
    raw = [set() for _ in range(size)]
    tentative = set()
    for source in range(2):
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0"]
        for i in range(18):
            uid = f"entry-{source}-{i}"
            a = rng.randint(-120, size + 90)
            b = a + rng.randint(0, 210)
            if i == 0:
                a, b = (-60, 0) if source == 0 else (size, size + 80)
            kind = rng.choice(["CONFIRMED"] * 4 + ["TENTATIVE", "CANCELLED"])
            transparent = rng.randrange(7) == 0
            lines += ["BEGIN:VEVENT", "UID:" + uid, "DTSTART:" + stamp(start + minutes(a)), "STATUS:" + kind]
            if b > a:
                lines += ["DTEND:" + stamp(start + minutes(b))]
            if transparent:
                lines += ["TRANSP:TRANSPARENT"]
            lines += ["END:VEVENT"]
            if kind == "TENTATIVE":
                tentative.add(uid)
            if transparent or a == b or kind == "CANCELLED" or (ignore and kind == "TENTATIVE"):
                continue
            for index in range(max(a - before, 0), min(b + after, size)):
                active[index].add(uid)
                if a <= index < b:
                    raw[index].add(uid)
        path = temp / f"part-{source}.ics"
        path.write_text("\n".join(lines + ["END:VCALENDAR"]))
        args.append(path)
    busy = query("busy", *args)
    assert busy["busy_seconds"] == 60 * sum(map(bool, active))
    assert busy["peak_events"] == max(map(len, active))
    assert busy["simultaneous_seconds"] == 60 * sum(len(items) > 1 for items in active)
    assert busy["tentative_only_seconds"] == 60 * sum(bool(items) and items <= tentative for items in active)
    assert reported(start, busy) == runs([bool(items) for items in active])
    pairs = Counter(pair for items in active for pair in combinations(sorted(items), 2))
    actual = Counter(pair for items in raw for pair in combinations(sorted(items), 2))
    conflicts = query("conflicts", *args)
    remaining = set(pairs)
    for conflict in conflicts["conflicts"]:
        pair = tuple(sorted(conflicts["events"][conflict[k]]["uid"] for k in ("first", "second")))
        remaining.remove(pair)
        assert pairs[pair] * 60 == conflict["overlap"]["seconds"]
        assert actual[pair] * 60 == conflict["actual_seconds"]
    assert not remaining
    hours = [(75, 105), (130, 170), (480, 750), (960, 1220), (1350, 1545)]
    work = temp / "days.work"
    closed = last - timedelta(days=1)
    work.write_text(f"week MO TU WE TH FR SA SU\nclosed {closed} Stock count\n")
    free = query("free", *args, "--work", work, "--min", minimum,
                 "--hours", "01:15-01:45,02:10-02:50,08:00-12:30,16:00-20:20,22:30-01:45")
    open_minutes = []
    for index in range(size):
        local = (start + minutes(index)).astimezone(zone)
        now = local.hour * 60 + local.minute
        day = local.date()
        opens = any(a <= now < b and day != closed for a, b in hours)
        tail = any(a <= now + 1440 < b and day - timedelta(days=1) != closed for a, b in hours)
        open_minutes.append(opens or tail)
    clear = [opened and not items for opened, items in zip(open_minutes, active)]
    wanted = [(a, b) for a, b in runs(clear) if b - a >= minimum]
    assert free["open_seconds"] == 60 * sum(open_minutes)
    assert free["free_seconds"] == 60 * sum(clear)
    assert free["blocked_seconds"] == 60 * (sum(open_minutes) - sum(clear))
    assert free["usable_seconds"] == 60 * sum(b - a for a, b in wanted)
    assert reported(start, free) == wanted, (clock, label, wanted, free)
    return size, len(pairs), len(wanted)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=1)
    parser.add_argument("--seed", type=int, default=4332)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive")
    rng = Random(args.seed)
    with TemporaryDirectory() as folder:
        results = [check_case(Path(folder), rng, *case) for case in DAYS * args.rounds]
    size, pairs, free = map(sum, zip(*results))
    print(f"Availability: {size} minute samples, {pairs} overlapping pairs, {free} qualifying openings")


if __name__ == "__main__":
    main()
