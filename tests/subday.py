from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import argparse

from reference import invoke, query

UTC = timezone.utc
DAYS = [
    ("America/New_York", "2026-03-08"),
    ("America/New_York", "2026-11-01"),
    ("Europe/Stockholm", "2026-03-29"),
    ("Europe/Stockholm", "2026-10-25"),
    ("Australia/Lord_Howe", "2026-04-05"),
    ("Australia/Lord_Howe", "2026-10-04"),
    ("Asia/Kathmandu", "2026-05-01"),
    ("UTC", "1969-12-31"),
]
STEPS = {"SECONDLY": 1, "MINUTELY": 60, "HOURLY": 3600, "DAILY": 86400}


def basic(dt):
    return dt.strftime("%Y%m%dT%H%M%S")


def utc(wall, zone):
    instant = wall.replace(tzinfo=zone).astimezone(UTC)
    return instant if instant.astimezone(zone).replace(tzinfo=None) == wall else None


def starts(zone, anchor, end, rate, stride, selectors, positions, limit, until, weekdays):
    width = STEPS[rate]
    current = anchor
    step = timedelta(seconds=width * stride)
    results = []
    while current < end and len(results) < limit:
        period = current
        current += step
        if weekdays and period.weekday() not in weekdays:
            continue
        fields = []
        for field, part in zip(("hour", "minute", "second"), (3600, 60, 1)):
            values = selectors.get(field)
            tick = getattr(period, field)
            if part >= width:
                fields.append([tick] if values is None or tick in values else [])
            else:
                fields.append(values or [getattr(anchor, field)])
        candidates = []
        for h, m, s in product(*fields):
            moment = utc(period.replace(hour=h, minute=m, second=s), zone)
            if moment is not None:
                candidates.append(moment)
        if positions:
            candidates = sorted({candidates[pos - 1 if pos > 0 else pos]
                                 for pos in positions if abs(pos) <= len(candidates)})
        results.extend(t for t in candidates if until is None or t <= until)
        if until is not None and current > until.replace(tzinfo=None) + timedelta(days=1):
            break
    return results[:limit]


def rule(rng, index, zone, anchor, end):
    rate = list(STEPS)[index % 4]
    stride = {"SECONDLY": rng.choice([17, 47, 67, 151]), "MINUTELY": rng.choice([1, 7, 11, 33]),
              "HOURLY": rng.choice([1, 2, 5]), "DAILY": rng.choice([1, 2])}[rate]
    parts = ["FREQ=" + rate, f"INTERVAL={stride}"]
    selectors = {}
    for field, size in (("hour", 24), ("minute", 60), ("second", 60)):
        if rng.randrange(4) != 0:
            extra = {1, 2, 3} if field == "hour" else set()
            choices = sorted({0, *extra, *rng.sample(range(1, size), rng.randint(1, 4))})
            selectors[field] = choices
            parts.append("BY" + field.upper() + "=" + ",".join(map(str, reversed(choices))))
    positions = [1, -1, 3] if selectors and rng.choice([True, False]) else []
    if positions:
        parts.append("BYSETPOS=1,-1,3")
    weekdays = []
    if index % 5 == 0:
        weekdays = [anchor.weekday(), (anchor.weekday() + 1) % 7]
        names = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
        parts.append("BYDAY=" + ",".join(names[d] for d in weekdays))
    if index % 3 == 0:
        until = None
        limit = rng.randint(3, 35)
        parts.append(f"COUNT={limit}")
    else:
        limit = 100000
        until = utc(anchor, zone) + timedelta(hours=rng.choice([6, 25, 30, 50]))
        parts.append("UNTIL=" + basic(until) + "Z")
    times = starts(zone, anchor, end, rate, stride, selectors, positions, limit, until, weekdays)
    assert times and times[0] == utc(anchor, zone)
    return ";".join(parts), times


def compare(work, rng, clock, label, cases):
    zone = ZoneInfo(clock)
    change = date.fromisoformat(label)
    first, last = change - timedelta(days=1), change + timedelta(days=2)
    anchor = datetime.combine(first, time())
    path = work / "appointments.ics"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    expected = {}
    for i in range(cases):
        uid = f"clock-{i}"
        text, times = rule(rng, i, zone, anchor, datetime.combine(last, time()))
        lines += ["BEGIN:VEVENT", "UID:" + uid, f"DTSTART;TZID={clock}:" + basic(anchor), "RRULE:" + text]
        if i % 4 == 2 and len(times) > 2:
            lines.append("EXDATE:" + basic(times.pop(1)) + "Z")
        lines.append("END:VEVENT")
        expected[uid] = times
    path.write_text("\n".join(lines + ["END:VCALENDAR"]))
    compared = 0
    for start in [first, change]:
        earliest = utc(datetime.combine(start, time()), zone)
        actual = defaultdict(list)
        for event in query("agenda", start, last, path, "--zone", clock)["events"]:
            instant = datetime.fromisoformat(event["start_utc"].replace("Z", "+00:00"))
            assert event["start"] == instant.astimezone(zone).isoformat()
            assert event["recurrence_id"] == basic(instant) + "Z"
            actual[event["uid"]].append(instant)
            compared += 1
        assert set(actual) <= set(expected)
        for uid, times in expected.items():
            wanted = [t for t in times if t >= earliest]
            assert actual[uid] == wanted, (clock, label, uid, start, actual[uid][:6], wanted[:6])
    return compared


def steward_checks():
    args = ["2026-03-27", "2026-03-30", "examples/stewards.ics", "--zone", "Europe/Stockholm"]
    events = query("agenda", *args)["events"]
    assert len(events) == 17
    floor = [item for item in events if item["uid"] == "floor-walk"]
    assert [item["start"][11:16] for item in floor] == ["00:45", "01:15", "03:20", "03:45", "04:15", "04:45"]
    assert floor[2]["recurrence_id"] == "20260329T011500Z" and floor[2]["location"] == "Gallery"
    export = invoke("export", *args, "--stamp", "2026-02-13T12:00Z")
    assert export.count("BEGIN:VEVENT") == 17 and "RRULE:" not in export
    assert "UID:floor-walk/20260329T011500Z" in export
    assert query("busy", *args)["busy_seconds"] == 6 * 480 + 6 * 600 + 5 * 30


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=8)
    parser.add_argument("--seed", type=int, default=39012)
    opts = parser.parse_args()
    rng = Random(opts.seed)
    with TemporaryDirectory() as temp:
        total = sum(compare(Path(temp), rng, clock, day, opts.cases) for clock, day in DAYS)
    steward_checks()
    print(f"Clock recurrences: {len(DAYS) * opts.cases} rules, {total} starts across {len(DAYS) * 2} windows")


if __name__ == "__main__":
    main()
