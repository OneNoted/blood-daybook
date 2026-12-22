from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import argparse
import calendar

from reference import invoke, query

WEEKDAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
DAY = timedelta(days=1)
FIRST = date(2023, 1, 1)
END = date(2035, 1, 1)


@lru_cache(maxsize=None)
def groups(freq, week_start):
    buckets = defaultdict(list)
    for off in range((END - FIRST).days):
        d = FIRST + off * DAY
        if freq == "DAILY":
            k = off
        elif freq == "WEEKLY":
            k = (d.toordinal() - 1 - week_start) // 7
        elif freq == "MONTHLY":
            k = 12 * d.year + d.month
        else:
            k = d.year
        buckets[k].append(d)
    return buckets


def select(rng, mode):
    if mode == 0:
        day = rng.randrange(7)
        allowed = sorted({day, (day + 3) % 7})
        return ("DAILY", "BYDAY=" + ",".join(WEEKDAYS[i] for i in allowed),
                lambda days: [d for d in days if d.weekday() in allowed])
    if mode == 1:
        chosen = rng.sample(range(7), rng.randint(1, 4))
        return ("WEEKLY", "BYDAY=" + ",".join(WEEKDAYS[i] for i in chosen),
                lambda days: [d for d in days if d.weekday() in chosen])
    if mode == 2:
        n = rng.choice([1, 2, 4, -1, -3])
        days_of_week = sorted(rng.sample(range(7), 3))
        text = ",".join(WEEKDAYS[d] for d in days_of_week)
        return ("MONTHLY", f"BYDAY={text};BYSETPOS={n}",
                lambda days: [[d for d in days if d.weekday() in days_of_week][n - 1 if n > 0 else n]])
    if mode == 3:
        n = rng.choice([1, 2, 4, -1, -2])
        key = rng.randrange(7)
        return ("MONTHLY", f"BYDAY={n}{WEEKDAYS[key]}",
                lambda days: [[d for d in days if d.weekday() == key][n - 1 if n > 0 else n]])
    if mode == 4:
        k = rng.choice([1, 2, 28, 29, 30, 31])
        return ("MONTHLY", f"BYMONTHDAY={k},-1",
                lambda days: [d for d in days if d.day in (k, calendar.monthrange(d.year, d.month)[1])])
    if mode == 5:
        month = rng.randrange(1, 13)
        key = rng.randrange(7)
        return ("YEARLY", f"BYMONTH={month};BYDAY=-1{WEEKDAYS[key]}",
                lambda days: [[d for d in days if d.month == month and d.weekday() == key][-1]])
    if mode == 6:
        key = rng.randrange(7)
        return ("YEARLY", f"BYDAY={WEEKDAYS[key]};BYSETPOS=2,-3",
                lambda days: [[d for d in days if d.weekday() == key][i] for i in (1, -3)])
    if mode == 7:
        return ("YEARLY", "BYYEARDAY=1,60,366,-1", lambda days: [days[0], days[59], days[-1]])
    if mode == 8:
        day = rng.choice([28, 29, 30, 31])
        return ("MONTHLY", "", lambda days: [d for d in days if d.day == day])
    return ("YEARLY", "", lambda days: [d for d in days if d.month == 2 and d.day == 29])


def basic(d):
    return d.strftime("%Y%m%d")


def series(rng, uid, mode):
    freq, by, choose = select(rng, mode)
    wkst = rng.randrange(7) if freq == "WEEKLY" else 0
    interval = rng.randint(1, 4)
    if mode == 9:
        interval = 1
    periods = groups(freq, wkst)
    candidates = [(k, choose(days)) for k, days in periods.items() if days[0] >= date(2023, 2, 1)]
    candidates = [(k, picks) for k, picks in candidates if picks]
    index, options = rng.choice(candidates[:min(len(candidates), 5)])
    anchor = rng.choice(options)
    picks = [d for k, items in candidates for d in items if d >= anchor and (k - index) % interval == 0]
    take = rng.randint(1, min(len(picks), 22))
    picks = picks[:take]
    limit = f"COUNT={take}" if rng.randrange(2) else f"UNTIL={basic(picks[-1])}"
    components = [f"FREQ={freq}", f"INTERVAL={interval}", f"WKST={WEEKDAYS[wkst]}", by, limit]
    rule = ";".join(value for value in components if value)
    lines = ["BEGIN:VEVENT", f"UID:{uid}", "DTSTART;VALUE=DATE:" + basic(anchor), "RRULE:" + rule]
    expected = {d: d for d in picks}
    if rng.randrange(2) and len(picks) > 1:
        excluded = rng.choice(picks)
        lines.append("EXDATE;VALUE=DATE:" + basic(excluded))
        del expected[excluded]
    if rng.randrange(2):
        add = anchor + rng.randint(1, 68) * DAY
        lines.append("RDATE;VALUE=DATE:" + basic(add) + "," + basic(anchor))
        if add not in picks:
            expected[add] = add
    lines.append("END:VEVENT")
    if rng.randrange(2) and expected:
        original = rng.choice(list(expected))
        lines.extend(["BEGIN:VEVENT", f"UID:{uid}", "RECURRENCE-ID;VALUE=DATE:" + basic(original)])
        if rng.randrange(2):
            new_day = original + rng.randint(1, 16) * DAY
            lines.append("DTSTART;VALUE=DATE:" + basic(new_day))
            expected[original] = new_day
        else:
            lines.append("STATUS:CANCELLED")
            del expected[original]
        lines.append("END:VEVENT")
    return lines, [(uid, basic(d), new_day.isoformat()) for d, new_day in expected.items() if new_day < END]


def trial(rng, path, count):
    body = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    expected = []
    for i in range(count):
        fields, due = series(rng, f"case-{i:04d}", i % 10)
        body.extend(fields)
        expected.extend(due)
    body.append("END:VCALENDAR")
    path.write_text("\n".join(body))
    for start, finish in [(FIRST, END), (date(2024, 2, 17), date(2026, 8, 29)), (date(2028, 1, 1), END)]:
        events = query("agenda", start, finish, path)["events"]
        wanted = sorted(entry for entry in expected if str(start) <= entry[2] < str(finish))
        found = sorted((e["uid"], e["recurrence_id"], e["start"]) for e in events)
        if wanted != found:
            difference = sorted(set(wanted) ^ set(found))
            raise AssertionError((start, finish, difference[:8], len(wanted), len(found)))
    return len(expected)


def daylight(path):
    body = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    wanted = []
    for zone, start, wall in [
        ("Europe/Stockholm", date(2026, 3, 15), time(2, 15)),
        ("America/New_York", date(2026, 10, 22), time(1, 45)),
        ("Australia/Lord_Howe", date(2026, 9, 29), time(2, 0)),
        ("Pacific/Apia", date(2011, 12, 24), time(8)),
    ]:
        clock = ZoneInfo(zone)
        local = datetime.combine(start, wall)
        stamp = local.strftime("%Y%m%dT%H%M%S")
        body.extend(["BEGIN:VEVENT", f"UID:{zone}", f"DTSTART;TZID={zone}:{stamp}",
                     "DURATION:PT35M", "RRULE:FREQ=DAILY;COUNT=20", "END:VEVENT"])
        accepted = 0
        while accepted < 20:
            instant = local.replace(tzinfo=clock).astimezone(timezone.utc)
            if instant.astimezone(clock).replace(tzinfo=None) == local:
                wanted.append((zone, instant.strftime("%Y%m%dT%H%M%SZ"), 2100))
                accepted += 1
            local += DAY
    path.write_text("\n".join(body + ["END:VCALENDAR"]))
    args = ["2011-01-01", "2027-01-01", path]
    events = query("agenda", *args)["events"]
    assert sorted((e["uid"], e["recurrence_id"], e["seconds"]) for e in events) == sorted(wanted)
    flat = invoke("export", *args, "--stamp", "2026-03-01T10:00Z")
    assert "RRULE" not in flat and flat.count("BEGIN:VEVENT") == len(wanted)
    path.write_bytes(flat.encode())
    copies = query("agenda", *args)["events"]
    assert [f"{e['uid']}/{e['recurrence_id']}" for e in events] == [e["uid"] for e in copies]
    assert [e["start_utc"] for e in events] == [e["start_utc"] for e in copies]
    return len(wanted)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=70)
    parser.add_argument("--seed", type=int, default=512334)
    args = parser.parse_args()
    if args.cases < 1:
        parser.error("--cases must be positive")
    rng = Random(args.seed)
    with TemporaryDirectory() as temp:
        path = Path(temp) / "rules.ics"
        total = sum(trial(rng, path, min(70, args.cases - n)) for n in range(0, args.cases, 70))
        print(f"Recurrence: {args.cases} series, {total} dates across three windows, {daylight(path)} zoned starts")


if __name__ == "__main__":
    main()
