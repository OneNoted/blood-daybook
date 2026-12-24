import json
import signal
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from itertools import islice
from pathlib import Path
from random import Random
from zoneinfo import ZoneInfo

from dateutil.rrule import rrulestr

UTC = timezone.utc
WEEKDAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
PER_FILE = 150


def stamp(moment):
    return moment.strftime("%Y%m%dT%H%M%S")


def some(rng, low, high, most):
    return sorted(rng.sample([n for n in range(low, high + 1) if n or low == 0], rng.randint(1, most)))


def random_rule(rng):
    frequency = rng.choice(["SECONDLY", "MINUTELY", "HOURLY", "DAILY", "WEEKLY", "MONTHLY", "YEARLY", "DAILY", "WEEKLY", "MONTHLY", "YEARLY"])
    within_day = frequency in ("SECONDLY", "MINUTELY", "HOURLY")
    every = {"SECONDLY": rng.choice([1, 7, 45, 3601]), "MINUTELY": rng.choice([1, 7, 33, 1441]), "HOURLY": rng.choice([1, 5, 25])}.get(frequency) or rng.randint(1, 4)
    parts = {"FREQ": frequency, "INTERVAL": every, "WKST": rng.choice(WEEKDAYS)}
    chance = lambda p: rng.random() < p
    weekly_numbers = frequency == "YEARLY" and chance(0.25)
    if weekly_numbers:
        parts["BYWEEKNO"] = some(rng, -53, 53, 3)
    if chance(0.3):
        parts["BYMONTH"] = some(rng, 1, 12, 5)
    if frequency != "WEEKLY" and chance(0.3):
        parts["BYMONTHDAY"] = some(rng, -31, 31, 5)
    if (frequency == "YEARLY" or within_day) and chance(0.15):
        parts["BYYEARDAY"] = some(rng, -366, 366, 6)
    if chance(0.5):
        days = rng.sample(WEEKDAYS, rng.randint(1, 5))
        if frequency == "MONTHLY" and chance(0.4):
            days = [f"{rng.choice([1, 2, 3, 4, 5, -1, -2, -5])}{day}" for day in days]
        elif frequency == "YEARLY" and not weekly_numbers and chance(0.4):
            limit = 5 if "BYMONTH" in parts else 53
            days = [f"{rng.choice([-1, 1]) * rng.randint(1, limit)}{day}" for day in days]
        parts["BYDAY"] = days
    for name, size in ("BYHOUR", 24), ("BYMINUTE", 60), ("BYSECOND", 60):
        if chance(0.25):
            parts[name] = some(rng, 0, size - 1, 3)
    if frequency != "WEEKLY" and len(parts) > 3 and chance(0.3):
        parts["BYSETPOS"] = some(rng, -4, 4, 3)
    return parts


def text_of(parts):
    return ";".join(f"{name}={','.join(map(str, value)) if isinstance(value, list) else value}" for name, value in parts.items())


def give_up(*_):
    raise TimeoutError


def starts_until(rule, start, end, most):
    signal.setitimer(signal.ITIMER_REAL, 0.3)
    try:
        return list(islice(rrulestr(f"{rule};UNTIL={stamp(end)}", dtstart=start), most))
    except (TimeoutError, ValueError):
        return []
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def random_series(rng):
    while True:
        parts = random_rule(rng)
        start = datetime(rng.randint(1995, 2030), rng.randint(1, 12), rng.randint(1, 28), rng.randrange(24), rng.randrange(60), rng.randrange(60))
        reach = timedelta(days={"SECONDLY": 0.3, "MINUTELY": 8, "HOURLY": 400}.get(parts["FREQ"], 366 * 30))
        rule = text_of(parts)
        found = starts_until(rule, start, start + reach, 1)
        if not found:
            continue
        start = found[0]
        found = starts_until(rule, start, start + reach, 300)
        if not found or found[0] != start:
            continue
        if rng.random() < 0.5:
            count = rng.randint(1, len(found))
            return start, f"{rule};COUNT={count}", found[:count]
        last = rng.choice(found)
        return start, f"{rule};UNTIL={stamp(last)}Z", [moment for moment in found if moment <= last]


def ask(program, folder, events, first, end, zone="UTC"):
    path = Path(folder) / "series.ics"
    path.write_text("\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", *events, "END:VCALENDAR", ""]))
    reply = subprocess.run([program, "agenda", first, end, path, "--zone", zone, "--json"], capture_output=True, text=True)
    if reply.returncode:
        raise SystemExit(reply.stderr)
    found = defaultdict(list)
    for event in json.loads(reply.stdout)["events"]:
        found[int(event["uid"])].append(datetime.fromisoformat(event["start_utc"]).replace(tzinfo=None))
    return found


def compare_rules(program, folder, rng, files):
    starts = 0
    for _ in range(files):
        series = [random_series(rng) for _ in range(PER_FILE)]
        events = [line for i, (start, rule, _) in enumerate(series)
                  for line in ("BEGIN:VEVENT", f"UID:{i}", f"DTSTART:{stamp(start)}Z", f"RRULE:{rule}", "END:VEVENT")]
        for first, end in ("1990-01-01", "2100-01-01"), ("2011-03-05", "2019-11-07"):
            found = ask(program, folder, events, first, end)
            low, high = datetime.fromisoformat(first), datetime.fromisoformat(end)
            for i, (start, rule, wanted) in enumerate(series):
                wanted = [moment for moment in wanted if low <= moment < high]
                if found[i] != wanted:
                    raise SystemExit(f"DTSTART:{stamp(start)}Z\nRRULE:{rule}\nmissing {sorted(set(wanted) - set(found[i]))[:5]}\nextra {sorted(set(found[i]) - set(wanted))[:5]}")
                starts += len(wanted)
    return starts


def compare_clock_changes(program, folder, rng):
    starts = 0
    for name, day in [("America/New_York", (2026, 3, 8)), ("America/New_York", (2026, 11, 1)), ("Europe/Stockholm", (2026, 3, 29)), ("Europe/Stockholm", (2026, 10, 25)),
                      ("Australia/Lord_Howe", (2026, 4, 5)), ("Australia/Lord_Howe", (2026, 10, 4)), ("Africa/Casablanca", (2026, 3, 22)), ("America/St_Johns", (2009, 11, 1))]:
        zone = ZoneInfo(name)
        start = datetime(*day) - timedelta(days=2)
        events, wanted = [], []
        for i in range(24):
            step = rng.choice([1, 7, 20, 30, 60, 95])
            begin = start + timedelta(minutes=rng.randrange(1440))
            count = rng.randint(3, min(1000, 5 * 1440 // step))
            events += ["BEGIN:VEVENT", f"UID:{i}", f"DTSTART;TZID={name}:{stamp(begin)}", f"RRULE:FREQ=MINUTELY;INTERVAL={step};COUNT={count}", "END:VEVENT"]
            moments = []
            wall = begin
            while len(moments) < count:
                instant = wall.replace(tzinfo=zone).astimezone(UTC)
                if instant.astimezone(zone).replace(tzinfo=None) == wall:
                    moments.append(instant.replace(tzinfo=None))
                wall += timedelta(minutes=step)
            wanted.append(moments)
        found = ask(program, folder, events, "2009-10-01", "2027-01-01")
        for i, moments in enumerate(wanted):
            if found[i] != sorted(moments):
                raise SystemExit(f"{name} {events[5 * i + 2]} {events[5 * i + 3]}: {sorted(set(found[i]) ^ set(moments))[:6]}")
            starts += len(moments)
    return starts


def main():
    signal.signal(signal.SIGALRM, give_up)
    program = str(Path(sys.argv[1]).resolve())
    files = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    rng = Random(20261224)
    with tempfile.TemporaryDirectory() as folder:
        starts = compare_rules(program, folder, rng, files)
        print(f"{files * PER_FILE} random rules agree with dateutil on {starts} starts")
        print(f"rules across 8 clock changes agree with zoneinfo on {compare_clock_changes(program, folder, rng)} starts")


if __name__ == "__main__":
    main()
