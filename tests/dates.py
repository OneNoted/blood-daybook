import argparse
import calendar
from datetime import date, timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from reference import ROOT, invoke, query

EPOCH = date(1970, 1, 1)
DAY = timedelta(days=1)


def labels(d):
    y, w, day = d.isocalendar()
    return f"{y:04d}-W{w:02d}-{day}", f"{d.year:04d}-{d.timetuple().tm_yday:03d}"


def match_day(data, d):
    assert data == {
        "date": d.isoformat(),
        "weekday": calendar.day_name[d.weekday()],
        "ordinal": d.timetuple().tm_yday,
        "iso_week": labels(d)[0],
        "unix_day": (d - EPOCH).days,
    }, (d, data)


def date_cases(rng, count):
    dates = [date.min, date.max, date(2000, 2, 29), date(1582, 10, 10), date(1900, 3, 1),
             date(2016, 1, 2), date(9999, 1, 1), EPOCH]
    dates.extend(date.fromordinal(rng.randint(1, date.max.toordinal())) for _ in range(count))
    for i, d in enumerate(dates):
        week, ordinal = labels(d)
        value = (week, ordinal, d.isoformat())[i % 3]
        match_day(query("date", value), d)
        if i % 4 == 0:
            report = query("week", week[:-2])
            monday = d - DAY * d.weekday()
            assert len(report["days"]) == min(7, 1 + (date.max - monday).days)
            for k, item in enumerate(report["days"]):
                match_day(item, monday + DAY * k)
    return len(dates)


def case_calendar(path, rng, count):
    start = date(2023, 1, 1)
    working = {0, 2, 3, 4, 6}
    decisions = {start + DAY * k: bool(rng.randrange(2)) for k in rng.sample(range(3 * 365), 127)}
    path.write_text("week MO WE TH FR SU\n" + "".join(
        f"{'open' if open_day else 'closed'} {d} Counter {i}\n" for i, (d, open_day) in enumerate(decisions.items())))
    args = ["--work", path]

    def is_open(d):
        return decisions.get(d, d.weekday() in working)

    totals = query("year", "2024", *args)
    assert totals["calendar_days"] == 366
    days = 0
    for month in range(1, 13):
        page = query("month", f"2024-{month:02d}", *args)
        expected = calendar.monthcalendar(2024, month)
        regular = 0
        assert totals["months"][month - 1] == page["totals"]
        for row, week in zip(page["rows"], expected, strict=True):
            for item, number in zip(row["days"], week, strict=True):
                if not number:
                    assert item is None
                    continue
                actual = date(2024, month, number)
                assert item["date"] == str(actual) and item["open"] == is_open(actual)
                assert item["exception"] == (actual in decisions)
                assert row["iso_week"] == labels(actual)[0][:-2]
                regular += is_open(actual)
        days += regular
        assert page["totals"]["working_days"] == regular
    assert totals["working_days"] == days and totals["days_off"] == 366 - days
    for _ in range(count):
        d = start + DAY * rng.randint(150, 920)
        steps = rng.randint(-120, 120)
        target = d
        left = abs(steps)
        while left:
            target += DAY if steps > 0 else -DAY
            left -= is_open(target)
        moved = query("move", d, steps, *args)
        match_day(moved["result"], target)
        assert moved["calendar_days"] == (target - d).days and moved["open"] == is_open(target)
        length = rng.randrange(400)
        span = query("span", d, d + DAY * length, *args)
        assert span["working_days"] == sum(is_open(d + i * DAY) for i in range(length))
        assert span["days_off"] + span["working_days"] == length


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=20)
    parser.add_argument("--seed", type=int, default=679173)
    args = parser.parse_args()
    version = invoke("--version").strip().split()[1]
    assert f'version: "{version}"' in (ROOT / "package.blood").read_text()
    rng = Random(args.seed)
    dates = date_cases(rng, args.cases)
    with TemporaryDirectory() as work:
        case_calendar(Path(work, "test.work"), rng, args.cases)
    for args_bad in [("date", "1900-02-29"), ("month", "2026-1"), ("date", "0001-01-01", "--add", "-1"),
                     ("move", "2020-02-29", "-"), ("week", "1900-W53")]:
        invoke(*args_bad, fail=True)
    print(f"Matched datetime for {dates} dates, a full leap-year grid, {args.cases} spans and {args.cases} workday moves")


if __name__ == "__main__":
    main()
