from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import csv
import io

from reference import invoke, query

UTC = timezone.utc
FIRST = date(2026, 3, 2)
END = date(2026, 4, 6)
ORGANIZER = ZoneInfo("Europe/Stockholm")
CLOCKS = [ORGANIZER, ZoneInfo("America/New_York"), ZoneInfo("Europe/London")]


def utc_label(value):
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def trial(weekday, minute, quorum):
    visits = []
    costs = [0, 0, 0]
    for week in range(5):
        day = FIRST + timedelta(days=weekday + 7 * week)
        start = datetime.combine(day, time(), ORGANIZER) + timedelta(minutes=minute)
        instant = start.astimezone(UTC)
        if day.day == 16 or (day.day == 25 and weekday == 2):
            continue
        attendance = []
        outside = []
        for zone, lower, upper, preferred in zip(CLOCKS, [840, 480, 810], [1050, 720, 990], [900, 540, 870]):
            local = instant.astimezone(zone)
            m = local.hour * 60 + local.minute
            present = lower <= m and m + 45 <= upper and not (zone == CLOCKS[2] and day.day == 11)
            attendance.append(present)
            outside.append(60 * sum(not preferred <= t < preferred + 90 for t in range(m, m + 45)) if present else 0)
        if not all(attendance[:2]) or sum(attendance) < quorum:
            continue
        costs = [a + b for a, b in zip(costs, outside)]
        visits.append((utc_label(instant), sum(attendance)))
    if not visits:
        return None
    key = (-len(visits), -min(v for _, v in visits), -sum(v for _, v in visits), max(costs), sum(costs), weekday, minute)
    return key, visits, costs


def check(root, quorum, allowed):
    path = root / "proof.team"
    path.write_text("""team Europe/Stockholm Proof group
member first required Europe/Stockholm Studio
hours MO,WE 14:00-17:30
prefer MO,WE 15:00-16:30
date 2026-03-16 closed
member second required America/New_York Courier
hours MO,WE 08:00-12:00
prefer MO,WE 09:00-10:30
member third optional Europe/London Proof
hours MO,WE 13:30-16:30
prefer MO,WE 14:30-16:00
date 2026-03-11 closed
member booth resource Europe/Stockholm Booth
hours MO,WE 14:00-17:30
date 2026-03-25 closed
""")
    args = ["weekly", FIRST, END, path, "--duration", 45, "--overlap", "--limit", 20,
            "--step", 15, "--max-missed", allowed, "--quorum", quorum]
    actual = query(*args)
    expected = []
    for day in (0, 2):
        for minute in range(840, 1050 - 44, 15):
            attempt = trial(day, minute, quorum)
            if attempt and len(attempt[1]) >= 5 - allowed:
                expected.append(attempt)
    expected.sort()
    assert actual["eligible"] == len(expected)
    assert len(actual["choices"]) == min(len(expected), 20)
    for result, (key, visits, costs) in zip(actual["choices"], expected):
        held = [d["visit"] for d in result["dates"] if d["visit"]]
        assert [(d["slot"]["start_utc"], d["people"]) for d in held] == visits
        assert [p["outside_seconds"] for p in result["preferences"]] == costs
        assert result["total_attendance"] == -key[2]
        assert result["worst_outside_seconds"] == key[3] and result["total_outside_seconds"] == key[4]
        assert len(result["dates"]) == 5
    rows = list(csv.DictReader(io.StringIO(invoke(*args, "--csv"))))
    assert len(rows) == 5 * len(actual["choices"]) and all(None not in row for row in rows)
    if not expected:
        return 0, 0
    chosen = min(3, len(actual["choices"]))
    output = invoke(*args, "--hold", chosen, "--uid", "example-run", "--title", "Review, print",
                    "--stamp", "2026-02-20T08:30Z", binary=True)
    for secret in [b"Booth", b"Courier", b"Studio", b"proof.team", b"ATTENDEE", b"METHOD:"]:
        assert secret not in output
    copy = root / "session.ics"
    copy.write_bytes(output)
    events = query("agenda", FIRST, END, copy, "--zone", ORGANIZER.key)["events"]
    assert [row["start_utc"] for row in events] == [value for value, _ in expected[chosen - 1][1]]
    assert all(row["status"] == "TENTATIVE" and row["seconds"] == 2700 for row in events)
    return len(expected), len(events)


def main():
    with TemporaryDirectory() as temp:
        results = [check(Path(temp), quorum, n) for quorum in (2, 3) for n in (0, 1, 2)]
    choices, imported = map(sum, zip(*results))
    print(f"Weekly: {len(results)} attendance policies, {choices} eligible patterns, {imported} imported visits")


if __name__ == "__main__":
    main()
