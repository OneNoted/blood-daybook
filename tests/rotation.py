from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import argparse
import csv
import io
import random

from reference import invoke, query

LOCATIONS = ["Europe/Stockholm", "America/New_York", "Asia/Kolkata", "Europe/London", "America/Toronto"]
DURATION = timedelta(hours=1)


@dataclass(frozen=True)
class Visit:
    start: datetime
    attendance: tuple[bool, ...]
    outside: tuple[int, ...]


def stamp(t):
    return t.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def clock(minutes):
    return f"{minutes // 60:02}:{minutes % 60:02}"


def shifts(times):
    return ",".join(f"{start:%H:%M}-{start + DURATION:%H:%M}" for start in times) or "closed"


def generate(rng, trial):
    weeks = rng.randint(2, 6)
    first = rng.choice([date(2026, 2, 23), date(2026, 3, 9), date(2026, 10, 5)])
    count = rng.randint(3, 5)
    quorum = rng.choice([2, 2, min(3, count), count])
    limit = rng.choice([0, weeks - 2, weeks - 2])
    organizer = ZoneInfo(rng.choice(["UTC", "Europe/Stockholm"]))
    days = [datetime.combine(first + timedelta(days=7 * w + 1), time(12), organizer) for w in range(weeks)]
    slots = [[d + k * DURATION for k in range(5)] for d in days]
    lines = [f"team {organizer} Harmonies {trial}"]
    windows = []
    zones = []
    allowed = []
    for person in range(count):
        role = "required" if person < 2 else "optional"
        zone = ZoneInfo(LOCATIONS[person])
        zones.append(zone)
        start = rng.choice(days).astimezone(zone)
        preferred = start.hour * 60 + start.minute + rng.randrange(-24, 230)
        end = preferred + rng.randrange(15, 127)
        windows.append((preferred, end))
        chances = 0.94 if role == "required" else 0.56
        available = {t for week in slots for t in week if rng.random() < chances}
        allowed.append(available)
        lines.extend([f"member p{person} {role} {zone} Desk {person}", "hours TU 00:00-24:00",
                      f"prefer TU {clock(preferred)}-{clock(end)}"])
        for week in slots:
            actual = [t.astimezone(zone) for t in week if t in available]
            lines.append(f"date {week[0].date()} {shifts(actual)}")
    resource = {t for week in slots for t in week if rng.random() < 0.88}
    lines.extend([f"member r resource {organizer} Room", "hours TU 12:00-17:00"])
    for week in slots:
        lines.append(f"date {week[0].date()} {shifts([t for t in week if t in resource])}")
    options = []
    for week in slots:
        group = []
        for t in week:
            present = tuple(t in times for times in allowed)
            if t not in resource or not all(present[:2]) or sum(present) < quorum:
                continue
            cost = []
            for i, (zone, (a, b)) in enumerate(zip(zones, windows)):
                local = t.astimezone(zone)
                minute = local.hour * 60 + local.minute
                cost.append(60 * sum(not a <= m < b for m in range(minute, minute + 60)) if present[i] else 0)
            group.append(Visit(t, present, tuple(cost)))
        options.append(group)
    return "\n".join(lines) + "\n", first, first + timedelta(weeks=weeks), quorum, limit, options


def grade(schedule):
    visits = len(schedule[0].attendance)
    misses = [0] * visits
    outside = [0] * visits
    prefix_misses = prefix_outside = total = 0
    for meeting in schedule:
        total += sum(meeting.attendance)
        for i in range(visits):
            misses[i] += int(not meeting.attendance[i])
            outside[i] += meeting.outside[i]
        prefix_misses += max(misses)
        prefix_outside += max(outside)
    return (-total, max(misses), max(outside), sum(outside), prefix_misses, prefix_outside,
            tuple(stamp(v.start) for v in schedule))


def compare(root, case):
    contents, first, end, quorum, limit, options = case
    roster = root / "rotating.team"
    roster.write_text(contents)
    args = ["rotate", first, end, roster, "--step", 60, "--duration", 60, "--days", "TU",
            "--hours", "12:00-17:00", "--quorum", quorum, "--max-missed", limit]
    actual = query(*args)
    assert [w["eligible"] for w in actual["weeks"]] == list(map(len, options))
    assert [w["best_people"] for w in actual["weeks"]] == [max((sum(v.attendance) for v in group), default=0) for group in options]
    empty = options.count([])
    assert empty == actual["empty_weeks"]
    calendar = [*args, "--hold", 1, "--title", "Rotation", "--uid", "round", "--stamp", "2026-01-01T00:00Z"]
    report = list(csv.DictReader(io.StringIO(invoke(*args, "--csv"))))
    assert [row["status"] for row in report] == [w["status"] for w in actual["weeks"]]
    if empty > limit:
        assert actual["score"] is None and not any(w["visit"] for w in actual["weeks"])
        assert "no schedule" in invoke(*calendar, fail=True)
        return 0, 0
    schedules = list(product(*(group for group in options if group)))
    reference = min(schedules, key=grade)
    total, absent, worst, overall, prefix_absent, prefix_worst, stamps = grade(reference)
    assert actual["total_attendance"] == -total
    assert actual["score"] == {
        "max_missed": absent, "worst_outside": worst, "total_outside": overall,
        "running_missed": prefix_absent, "running_outside": prefix_worst,
    }
    visits = [w["visit"] for w in actual["weeks"] if w["visit"]]
    assert tuple(item["slot"]["start_utc"] for item in visits) == stamps
    assert tuple(row["start_utc"] for row in report if row["start_utc"]) == stamps
    for item, meeting in zip(visits, reference):
        expected = [*meeting.attendance, True]
        assert [x["available"] for x in item["attendance"]] == expected
        assert [x["outside_seconds"] for x in item["attendance"]] == [*meeting.outside, 0]
    for i, summary in enumerate(actual["preferences"]):
        assert summary["visits"] == sum(meeting.attendance[i] for meeting in reference)
        assert summary["outside_seconds"] == sum(meeting.outside[i] for meeting in reference)
    hold = root / "hold.ics"
    hold.write_bytes(invoke(*calendar, binary=True))
    events = query("agenda", first, end, hold)["events"]
    assert tuple(evt["start_utc"] for evt in events) == stamps and all(evt["status"] == "TENTATIVE" for evt in events)
    return len(schedules), len(events)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=14)
    parser.add_argument("--seed", type=int, default=85191)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    schedules = visits = 0
    with TemporaryDirectory() as temp:
        for i in range(args.cases):
            case = generate(rng, i)
            try:
                n, count = compare(Path(temp), case)
            except Exception:
                print(f"Seed {args.seed}, case {i}\n{case[0]}")
                raise
            schedules += n
            visits += count
    print(f"Rotation: {args.cases} teams, {schedules} schedules enumerated, {visits} meetings imported")


if __name__ == "__main__":
    main()
