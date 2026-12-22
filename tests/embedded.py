from calendar import monthrange
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from reference import invoke, query

UTC = timezone.utc


def sunday(year, month, ordinal):
    days = [datetime(year, month, d, 2, 15, tzinfo=UTC) for d in range(1, monthrange(year, month)[1] + 1)]
    return [day for day in days if day.weekday() == 6][ordinal - 1 if ordinal > 0 else ordinal]


def offset(minutes):
    sign = "+" if minutes >= 0 else "-"
    return f"{sign}{abs(minutes) // 60:02d}{abs(minutes) % 60:02d}"


def observance(title, month, nth, before, after):
    anchor = sunday(1998, month, nth)
    return [f"BEGIN:{title}", anchor.strftime("DTSTART:%Y%m%dT%H%M%S"),
            "TZOFFSETFROM:" + offset(before), "TZOFFSETTO:" + offset(after),
            f"RRULE:FREQ=YEARLY;BYMONTH={month};BYDAY={nth}SU", f"END:{title}"]


def case(folder, name, begin, end, normal, summer):
    path = folder / f"{name}.ics"
    key = f"Workshop/{name}"
    body = ["BEGIN:VCALENDAR", "VERSION:2.0", "BEGIN:VTIMEZONE", f"TZID:{key}"]
    body += observance("DAYLIGHT", *begin, normal, summer)
    body += observance("STANDARD", *end, summer, normal)
    body += ["END:VTIMEZONE", "END:VCALENDAR"]
    path.write_text("\n".join(body))
    count = 0
    for year in (1998, 1999, 2000, 2026, 2039, 2100, 2400, 7999):
        expected = sorted([(sunday(year, *begin) - timedelta(minutes=normal), normal, summer),
                           (sunday(year, *end) - timedelta(minutes=summer), summer, normal)])
        rows = query("transitions", key, year, "--calendar", path)["transitions"]
        assert len(rows) == 2
        for row, (dt, before, after) in zip(rows, expected):
            assert row["unix_seconds"] == int(dt.timestamp())
            assert row["before"]["offset_seconds"] == before * 60 and row["after"]["offset_seconds"] == after * 60
            assert row["delta_seconds"] == (after - before) * 60
            for field, seconds, minutes in [("before", -1, before), ("after", 0, after)]:
                wall = dt + timedelta(seconds=seconds, minutes=minutes)
                assert row[field]["local"] == wall.replace(tzinfo=None).isoformat()
            count += 1
    return count


def scopes(folder):
    custom = folder / "first.ics"
    system = folder / "second.ics"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    embedded = ["BEGIN:VTIMEZONE", "TZID:Europe/Stockholm", "BEGIN:STANDARD",
                "DTSTART:20200101T000000", "TZOFFSETFROM:-051525", "TZOFFSETTO:-051525",
                "END:STANDARD", "END:VTIMEZONE"]
    end = ["BEGIN:VEVENT", "UID:key", "DTSTART;TZID=Europe/Stockholm:20260307T120000",
           "END:VEVENT", "END:VCALENDAR"]
    custom.write_text("\n".join(lines + embedded + end))
    system.write_text("\n".join(lines + end))
    for files in ((custom, system), (system, custom)):
        view = query("agenda", "2026-03-07", "2026-03-08", *files)
        assert [row["start_utc"] for row in view["events"]] == ["2026-03-07T11:00:00Z", "2026-03-07T17:15:25Z"]
        assert view["sources"][files.index(system)]["embedded_zones"] == []
        assert view["sources"][files.index(custom)]["embedded_zones"] == ["Europe/Stockholm"]
    custom.write_text("\n".join(lines + embedded[:-2] + ["RRULE:FREQ=YEARLY"] + embedded[-2:] + end))
    assert "ongoing" in invoke("check", custom, fail=True)


def main():
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        changes = case(folder, "North", (3, 2), (10, -1), -210, -165)
        changes += case(folder, "South", (10, 1), (4, 3), 570, 600)
        changes += case(folder, "East", (2, 4), (9, -1), 345, 405)
        scopes(folder)
    print(f"Embedded clocks: {changes} computed transitions, both shadowing orders and second-resolution offsets")


if __name__ == "__main__":
    main()
