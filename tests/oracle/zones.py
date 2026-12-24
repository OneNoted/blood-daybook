import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random
from zoneinfo import ZoneInfo, available_timezones

UTC = timezone.utc
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
PROGRAM = str(Path(sys.argv[1]).resolve())
ZONES = Path("/usr/share/zoneinfo")
REPEATED_AND_SKIPPED = [
    ("America/New_York", "2024-11-03T01:30:17"), ("America/New_York", "2024-03-10T02:25"), ("Europe/Stockholm", "2024-03-31T02:00"),
    ("Europe/Stockholm", "2024-03-31T03:00"), ("Australia/Lord_Howe", "2024-04-07T01:45"), ("Australia/Lord_Howe", "2024-10-06T02:01"),
    ("Pacific/Apia", "2011-12-30T12:15:32"), ("Asia/Kathmandu", "1986-01-01T00:02"), ("America/New_York", "2050-03-13T02:30"),
    ("Europe/London", "1881-03-02T18:09"),
]


def seconds(instant):
    return (instant - EPOCH) // timedelta(seconds=1)


def ask(*words):
    reply = subprocess.run([PROGRAM, *map(str, words), "--json"], capture_output=True, text=True)
    return json.loads(reply.stdout) if reply.returncode == 0 else reply.stderr


def reading(instant, name):
    local = instant.astimezone(ZoneInfo(name))
    return {"local": local.replace(tzinfo=None).isoformat(), "offset_seconds": local.utcoffset().total_seconds(), "abbreviation": local.tzname(), "weekday": local.strftime("%A")}


def same(actual, instant, name):
    wanted = reading(instant, name)
    found = {key: actual[key] for key in wanted}
    assert actual["zone"] == name and found == wanted, (name, instant, found, wanted)


def check_instants(names, instants):
    for instant in instants:
        known = [name for name in names if reading(instant, name)["abbreviation"] != "-00"]
        for i in range(0, len(known), 75):
            group = known[i:i + 75]
            [view] = ask("at", seconds(instant), *group)["instants"]
            for actual, name in zip(view["clocks"], group, strict=True):
                same(actual, instant, name)
    return len(instants) * len(names)


def changes_by_search(name, year):
    def state(instant):
        local = instant.astimezone(ZoneInfo(name))
        return local.utcoffset(), local.tzname(), bool(local.dst())

    changes = []
    low, end = datetime(year, 1, 1, tzinfo=UTC) - timedelta(seconds=1), datetime(year + 1, 1, 1, tzinfo=UTC) - timedelta(seconds=1)
    while low < end:
        high = min(low + timedelta(hours=6), end)
        after = high
        if state(low) != state(high):
            while high - low > timedelta(seconds=1):
                middle = low + timedelta(seconds=(high - low) // timedelta(seconds=2))
                low, high = (middle, high) if state(middle) == state(low) else (low, middle)
            changes.append(high)
        low = after
    return changes


def check_year(name, year):
    rows = ask("transitions", name, year)["transitions"]
    changes = changes_by_search(name, year)
    assert [row["unix_seconds"] for row in rows] == list(map(seconds, changes)), (name, year)
    for row, instant in zip(rows, changes):
        same(row["before"], instant - timedelta(seconds=1), name)
        same(row["after"], instant, name)
    return len(rows)


def check_local(name, text):
    wall = datetime.fromisoformat(text)
    trials = sorted({wall.replace(tzinfo=ZoneInfo(name), fold=fold).astimezone(UTC) for fold in (0, 1)})
    real = [instant for instant in trials if instant.astimezone(ZoneInfo(name)).replace(tzinfo=None) == wall]
    if len(real) != 1:
        assert ("occurs twice" if real else "skip from") in ask("convert", text, name)
    choices = [("--fold", "both", real)] if real else [("--gap", "forward", trials[1:]), ("--gap", "backward", trials[:1])]
    if len(real) == 2:
        choices += [("--fold", "earlier", real[:1]), ("--fold", "later", real[1:])]
    for option, value, wanted in choices:
        views = ask("convert", text, name, option, value)["instants"]
        assert [view["unix_seconds"] for view in views] == list(map(seconds, wanted)), (name, text, option, value)


def main():
    rng = Random(39647)
    names = sorted(name for name in available_timezones() if name != "localtime" and (ZONES / name).is_file())
    instants = [datetime(1881, 4, 3, tzinfo=UTC), datetime(1901, 12, 31, tzinfo=UTC), datetime(2038, 1, 19, tzinfo=UTC), datetime(2412, 1, 23, tzinfo=UTC)]
    instants += [EPOCH + timedelta(seconds=rng.randrange(-5_247_000_000, 18_500_000_000)) for _ in range(60)]
    print(f"{len(names)} zones agree with zoneinfo at {check_instants(names, instants)} instants")
    years = [(name, year) for name in names for year in (rng.randint(1890, 2036), rng.randint(2037, 2400)) if reading(datetime(year, 1, 1, tzinfo=UTC), name)["abbreviation"] != "-00"]
    print(f"{len(years)} years agree on {sum(check_year(*year) for year in rng.sample(years, 250))} clock changes in a sample of 250")
    for name, text in REPEATED_AND_SKIPPED:
        check_local(name, text)
    print(f"{len(REPEATED_AND_SKIPPED)} repeated and skipped local times agree")


if __name__ == "__main__":
    main()
