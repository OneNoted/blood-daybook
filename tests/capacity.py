from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from itertools import groupby
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import csv
import io

from reference import invoke, query

UTC = timezone.utc
DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)
CODES = "MO TU WE TH FR SA SU".split()


def week_key(day, first):
    middle = day + (3 - (day.weekday() - first) % 7) * DAY
    week = (middle.timetuple().tm_yday - 1) // 7 + 1
    if first == 0:
        assert (middle.year, week) == day.isocalendar()[:2]
    return middle.year, week


def week_rules(work):
    first, end = date(1994, 12, 21), date(2041, 1, 15)
    records = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    expected = {}
    for key, code in enumerate(CODES):
        years = defaultdict(list)
        for i in range((end - first).days):
            current = first + i * DAY
            owner, week = week_key(current, key)
            years[owner].append((current, week))
        for mode, numbers, allowed, interval in [
            ("ends", "1,-1,53", (0, 3, 5), 1),
            ("long", "53", (4,), 1),
            ("third", "3,-3", (2, 6), 3),
            ("all", "1", (), 2),
        ]:
            uid = f"visits-{code}-{mode}"
            selected = []
            for year in range(1995, 2041, interval):
                days = years[year]
                length = len(days) // 7
                assert length in (52, 53)
                requested = [int(n) for n in numbers.split(",")]
                selected += [day for day, n in days if (n in requested or n - length - 1 in requested)
                             and (not allowed or day.weekday() in allowed)]
            expected[uid] = selected
            fields = f"FREQ=YEARLY;BYWEEKNO={numbers};WKST={code};INTERVAL={interval}"
            if allowed:
                fields += ";BYDAY=" + ",".join(CODES[d] for d in allowed)
            records += ["BEGIN:VEVENT", "UID:" + uid, "DTSTART;VALUE=DATE:" + selected[0].strftime("%Y%m%d"),
                        "RRULE:" + fields, "END:VEVENT"]
    path = work / "numbers.ics"
    path.write_text("\n".join(records + ["END:VCALENDAR"]))
    total = 0
    for start, stop in [(date(1995, 1, 9), date(2040, 12, 20)), (date(2025, 12, 26), date(2027, 1, 9))]:
        visits = query("agenda", start, stop, path)["events"]
        actual = defaultdict(list)
        for visit in visits:
            actual[visit["uid"]].append(date.fromisoformat(visit["start"]))
        assert set(actual) <= set(expected)
        for uid, days in expected.items():
            wanted = [d for d in days if start <= d < stop]
            assert actual[uid] == wanted, (uid, start, stop, len(actual[uid]), len(wanted))
        total += len(visits)
    return total


def label(day, by, key):
    if by == "week":
        year, n = week_key(day, key)
        return f"{year}-W{n:02}"
    if by == "month":
        return day.isoformat()[:7]
    return day.isoformat()


def totals(samples):
    result = dict(elapsed_seconds=0, open_seconds=0, free_seconds=0, blocked_seconds=0,
                  usable_seconds=0, longest_free_seconds=0, busy_seconds=0, outside_seconds=0,
                  simultaneous_seconds=0, tentative_only_seconds=0, peak_events=0)
    run = 0
    for sample in samples:
        if sample is None:
            run = 0
            continue
        result["elapsed_seconds"] += 60
        opened, count, firm, usable = sample
        result["open_seconds"] += 60 * opened
        result["busy_seconds"] += 60 * bool(count)
        result["usable_seconds"] += 60 * usable
        result["tentative_only_seconds"] += 60 * (count and not firm)
        result["simultaneous_seconds"] += 60 * (count > 1)
        result["peak_events"] = max(result["peak_events"], count)
        if count:
            result["blocked_seconds" if opened else "outside_seconds"] += 60
        if opened and not count:
            run += 60
            result["free_seconds"] += 60
            result["longest_free_seconds"] = max(result["longest_free_seconds"], run)
        else:
            run = 0
    return result


def compare(work, rng, clock, label_date, key):
    zone = ZoneInfo(clock)
    first = date.fromisoformat(label_date)
    end = first + 9 * DAY
    closed = first + 3 * DAY
    start, stop = [datetime.combine(d, time(), zone).astimezone(UTC) for d in (first, end)]
    size = int((stop - start) / MINUTE)
    calendar = work / "visits.ics"
    shifts = work / "shift.work"
    shifts.write_text("week MO TU WE TH FR SA SU\nclosed " + str(closed) + " Inspection\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    before, after = rng.randrange(26), rng.randrange(32)
    ignore, minimum = rng.choice([True, False]), rng.choice([55, 165, 235])
    counts, firm = [0] * size, [0] * size
    for index in range(60):
        a = rng.randrange(-90, size + 90)
        b = a + rng.randrange(1, 220)
        tentative = rng.randrange(3) == 1
        lines += ["BEGIN:VEVENT", f"UID:private-{index}", "SUMMARY:Studio secret",
                  "DTSTART:" + (start + a * MINUTE).strftime("%Y%m%dT%H%M%SZ"), f"DURATION:PT{b-a}M",
                  "STATUS:" + ("TENTATIVE" if tentative else "CONFIRMED"), "END:VEVENT"]
        if tentative and ignore:
            continue
        for i in range(max(a - before, 0), min(size, b + after)):
            counts[i] += 1
            firm[i] += int(not tentative)
    calendar.write_text("\n".join(lines + ["END:VCALENDAR"]))
    days = []
    opened = []
    for i in range(size):
        local = (start + i * MINUTE).astimezone(zone)
        d = local.date()
        m = 60 * local.hour + local.minute
        days.append(d)
        opened.append((m < 195 and d - DAY != closed) or
                      (d != closed and (480 <= m < 600 or 735 <= m < 960 or m >= 1320)))
    usable = []
    for free, group in groupby(opened[i] and not counts[i] for i in range(size)):
        length = len(list(group))
        usable.extend([free and length >= minimum] * length)
    samples = list(zip(opened, counts, firm, usable))
    total = totals(samples)
    args = [first, end, calendar, "--zone", clock, "--before", before, "--after", after,
            "--hours", "08:00-10:00,12:15-16:00,22:00-03:15", "--work", shifts, "--min", minimum]
    if ignore:
        args.append("--ignore-tentative")
    rows = 0
    for by in ("day", "week", "month"):
        extra = ["--by", by]
        if by == "week":
            extra += ["--week-start", CODES[key]]
        view = query("capacity", *args, *extra)
        assert view["zone"] == clock and view["by"] == by and view["minimum_seconds"] == minimum * 60
        assert all(view["total"][k] == v for k, v in total.items()), (clock, by, view["total"], total)
        groups = defaultdict(list)
        for i in range((end - first).days):
            d = first + i * DAY
            groups[label(d, by, key)].append(d)
        assert len(view["periods"]) == len(groups)
        for item, (name, dates) in zip(view["periods"], groups.items()):
            assert item["period"] == name
            assert item["first"] == str(dates[0]) and item["end_exclusive"] == str(dates[-1] + DAY)
            partial = label(dates[0] - DAY, by, key) == name or label(dates[-1] + DAY, by, key) == name
            assert item["partial"] == partial
            expected = totals(sample if dates[0] <= d <= dates[-1] else None for d, sample in zip(days, samples))
            assert all(item[k] == v for k, v in expected.items()), (clock, item, expected)
            rows += 1
        if by == "week":
            data = invoke("capacity", *args, *extra, "--csv")
            assert "Studio" not in data and "private-" not in data and ".ics" not in data
            parsed = list(csv.DictReader(io.StringIO(data)))
            assert len(parsed) == len(view["periods"])
            for csv_row, row in zip(parsed, view["periods"]):
                assert set(csv_row) == set(row)
                assert all(csv_row[k] == (str(v).lower() if isinstance(v, bool) else str(v)) for k, v in row.items())
    return size, rows


def main():
    rng = Random(134860)
    cases = [
        ("Europe/Stockholm", "2026-03-26"), ("America/New_York", "2026-10-28"),
        ("Australia/Lord_Howe", "2026-04-01"), ("Australia/Lord_Howe", "2026-09-29"),
        ("Pacific/Apia", "2011-12-27"), ("Asia/Kathmandu", "2026-12-28"), ("UTC", "1969-12-28"),
        ("America/St_Johns", "2009-10-27"),
    ]
    with TemporaryDirectory() as temp:
        work = Path(temp)
        visits = week_rules(work)
        values = [compare(work, rng, clock, day, i % 7) for i, (clock, day) in enumerate(cases)]
    size, rows = map(sum, zip(*values))
    print(f"Capacity: {visits} week-numbered dates, {size} elapsed minutes and {rows} period summaries")


if __name__ == "__main__":
    main()
