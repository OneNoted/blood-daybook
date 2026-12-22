import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random
from zoneinfo import ZoneInfo, available_timezones

from reference import invoke, query

UTC = timezone.utc
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
CITIES = [
    "UTC", "Africa/Cairo", "Africa/Casablanca", "America/Los_Angeles", "America/New_York",
    "America/Nuuk", "America/Santiago", "America/St_Johns", "Asia/Gaza", "Asia/Kathmandu",
    "Asia/Kolkata", "Asia/Tokyo", "Asia/Jerusalem", "Australia/Adelaide", "Australia/Lord_Howe",
    "Australia/Sydney", "Etc/GMT+7", "Europe/Dublin", "Europe/London", "Europe/Stockholm",
    "Pacific/Apia", "Pacific/Chatham", "Pacific/Kiritimati", "Pacific/Norfolk",
]


def epoch(instant):
    return int((instant - EPOCH).total_seconds())


def check_reading(actual, instant, zone):
    dt = instant.astimezone(ZoneInfo(zone))
    assert actual["zone"] == zone
    assert actual["local"] == dt.replace(tzinfo=None).isoformat(), (instant, dt, actual)
    assert actual["offset_seconds"] == dt.utcoffset().total_seconds(), (instant, dt, actual)
    assert actual["abbreviation"] == dt.tzname(), (instant, dt, actual)
    assert actual["weekday"] == dt.strftime("%A"), (instant, dt, actual)


def check_projection(instant, names):
    known = []
    for name in names:
        if instant.astimezone(ZoneInfo(name)).tzname() == "-00":
            assert "unspecified" in invoke("at", epoch(instant), name, fail=True)
        else:
            known.append(name)
    names = known
    for i in range(0, len(names), 75):
        group = names[i:i + 75]
        [view] = query("at", epoch(instant), *group)["instants"]
        assert view["utc"] == instant.strftime("%Y-%m-%dT%H:%M:%SZ")
        for actual, zone in zip(view["clocks"], group, strict=True):
            check_reading(actual, instant, zone)


def transition_oracle(name, year):
    zone = ZoneInfo(name)
    start = datetime(year, 1, 1, tzinfo=UTC)
    end = datetime(year + 1, 1, 1, tzinfo=UTC)

    def state(t):
        local = t.astimezone(zone)
        return local.utcoffset(), local.tzname(), bool(local.dst())

    transitions = []
    prev = start - timedelta(seconds=1)
    while prev < end - timedelta(seconds=1):
        right = min(prev + timedelta(hours=4), end - timedelta(seconds=1))
        if state(prev) != state(right):
            lo = prev
            hi = right
            while hi - lo > timedelta(seconds=1):
                mid = lo + timedelta(seconds=int((hi - lo).total_seconds()) // 2)
                if state(mid) == state(lo):
                    lo = mid
                else:
                    hi = mid
            transitions.append(hi)
        prev = right
    return transitions


def check_year(name, year):
    rows = query("transitions", name, year)["transitions"]
    oracle = transition_oracle(name, year)
    assert len(rows) == len(oracle), (name, year, rows, oracle)
    for edge, instant in zip(rows, oracle, strict=True):
        assert edge["unix_seconds"] == epoch(instant)
        check_reading(edge["before"], instant - timedelta(seconds=1), name)
        check_reading(edge["after"], instant, name)
        jump = edge["after"]["offset_seconds"] - edge["before"]["offset_seconds"]
        assert edge["delta_seconds"] == jump
        assert edge["kind"] == ("gap" if jump > 0 else "fold" if jump < 0 else "label")
    return len(rows)


def check_inverse(name, raw):
    wall = datetime.fromisoformat(raw)
    zone = ZoneInfo(name)
    trials = {wall.replace(tzinfo=zone, fold=f).astimezone(UTC) for f in (0, 1)}
    valid = sorted(t for t in trials if t.astimezone(zone).replace(tzinfo=None) == wall)
    args = ("convert", raw, name, "Asia/Tokyo")
    if len(valid) != 1:
        assert ("occurs twice" if valid else "nonexistent") in invoke(*args, fail=True)
    if valid:
        variants = [(["--fold", "both"], valid)]
        if len(valid) == 2:
            variants += [(["--fold", "earlier"], valid[:1]), (["--fold", "later"], valid[1:])]
    else:
        variants = [(["--gap", "forward"], [max(trials)]), (["--gap", "backward"], [min(trials)])]
    for flags, instants in variants:
        rows = query(*args, *flags)["instants"]
        for view, expected in zip(rows, instants, strict=True):
            assert view["unix_seconds"] == epoch(expected)
            shift = expected.astimezone(zone).replace(tzinfo=None) - wall
            assert view["shifted_seconds"] == shift.total_seconds()
            check_reading(view["clocks"][0], expected, name)
            check_reading(view["clocks"][1], expected, "Asia/Tokyo")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--seed", type=int, default=39647)
    args = parser.parse_args()
    rng = Random(args.seed)
    names = CITIES
    if args.all:
        names = [name for name in sorted(available_timezones()) if name not in ("Factory", "localtime", "posixrules")
                 and (Path("/usr/share/zoneinfo") / name).is_file()]
    samples = [datetime(*ymd, tzinfo=UTC) for ymd in [(1881, 4, 3), (1901, 12, 31), (1919, 6, 8),
               (1970, 1, 1), (2026, 11, 3), (2038, 1, 19), (2055, 6, 30), (2412, 1, 23)]]
    samples += [EPOCH + timedelta(seconds=rng.randrange(-5247000000, 18500000000)) for _ in range(args.samples)]
    for instant in samples:
        check_projection(instant, names)
    changes = sum(check_year(name, year) for name, year in [
        ("Europe/Stockholm", 2024), ("America/New_York", 2050), ("Pacific/Apia", 2011),
        ("Asia/Kathmandu", 1985), ("Australia/Lord_Howe", 2120), ("Africa/Casablanca", 2024),
        ("Europe/Dublin", 2112), ("Pacific/Chatham", 2044), ("Asia/Gaza", 2350),
        ("America/Nuuk", 2150), ("America/Santiago", 2052), ("Asia/Tokyo", 2024)])
    cases = [
        ("America/New_York", "2024-11-03T01:30:17"), ("America/New_York", "2024-03-10T02:25"),
        ("Europe/Stockholm", "2024-03-31T02:00"), ("Europe/Stockholm", "2024-03-31T03:00"),
        ("Australia/Lord_Howe", "2024-04-07T01:45"), ("Australia/Lord_Howe", "2024-10-06T02:01"),
        ("Pacific/Apia", "2011-12-30T12:15:32"), ("Asia/Kathmandu", "1986-01-01T00:02"),
        ("America/New_York", "2050-03-13T02:30"), ("Europe/London", "1881-03-02T18:09"),
    ]
    for name, raw in cases:
        check_inverse(name, raw)
    print(f"Matched zoneinfo on {len(samples) * len(names)} projections in {len(names)} zones, "
          f"{changes} clock transitions and {len(cases)} local inversions")


if __name__ == "__main__":
    main()
