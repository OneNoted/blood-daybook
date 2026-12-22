from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import csv
import io

from reference import invoke, query

UTC = timezone.utc
STAMP = "2026-02-01T10:11:12Z"
FIELDS = "uid summary location description status transparent busy all_day start end_exclusive start_utc end_utc seconds".split()


def utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


def extents(event):
    return {key: event[key] for key in FIELDS}


def round_trip(root, files, zone, dates):
    args = [*dates, *files, "--zone", zone]
    reading = query("agenda", *args)
    assert reading["zone"] == zone
    events = reading["events"]
    assert events and [e["start_utc"] for e in events] == sorted(e["start_utc"] for e in events)
    csv_values = list(csv.DictReader(io.StringIO(invoke("agenda", *args, "--csv"))))
    assert len(events) == len(csv_values)
    for event, row in zip(events, csv_values):
        assert set(event) == set(row), (zone, event, row)
        for key, value in event.items():
            text = str(value).lower() if isinstance(value, bool) else str(value)
            assert text == row[key], (key, text, row[key])
        begin, end = [utc(event[key]) for key in ("start_utc", "end_utc")]
        assert end - begin == timedelta(seconds=event["seconds"])
        for stamp, value in [(begin, event["start"]), (end, event["end_exclusive"])]:
            local = stamp.astimezone(ZoneInfo(zone))
            assert (local.date().isoformat() if event["all_day"] else local.isoformat()) == value
    blocked = query("agenda", *args, "--busy")["events"]
    assert blocked == [e for e in events if e["seconds"] > 0 and not e["transparent"]]
    data = invoke("export", *args, "--stamp", STAMP, binary=True)
    physical = data.split(b"\r\n")
    assert physical[-1] == b"" and physical[-2] == b"END:VCALENDAR"
    for line in physical[:-1]:
        assert 0 < len(line) <= 75 and b"\r" not in line and b"\n" not in line
        line.decode()
    flat = data.replace(b"\r\n ", b"").decode()
    assert flat.count("DTSTAMP:20260201T101112Z\r\n") == len(events)
    assert flat.count("BEGIN:VEVENT\r\n") == len(events) == flat.count("END:VEVENT\r\n")
    assert "TZID=" not in flat and "VALARM" not in flat and "METHOD:" not in flat
    result = root / "export.ics"
    result.write_bytes(data)
    returned = query("agenda", *dates, result, "--zone", zone)["events"]
    assert sorted(map(extents, events), key=lambda x: x["uid"]) == sorted(map(extents, returned), key=lambda x: x["uid"])
    return {e["uid"]: e for e in events}


def examples(root):
    count = 0
    for zone in ("Europe/Stockholm", "America/New_York", "Asia/Kathmandu", "Australia/Lord_Howe", "UTC"):
        values = round_trip(root, ["examples/press.ics", "examples/shift.ics"], zone, ["2026-01-01", "2027-01-01"])
        assert len(values) == 10 and "press-spare-26" not in values
        assert values["relay-dst"]["seconds"] == values["relay-back"]["seconds"] == 3600
        assert values["relay-handoff"]["end_utc"] == "2026-03-07T17:00:00Z"
        assert values["press-proof-26"]["start"].startswith("2026-03-07T14:15:00")
        assert values["press-collect-26"]["seconds"] == 0
        count += len(values)
    return count


def edges(root):
    title = 'Corner "B", local mill; indigo 🟦 and tea. ' * 14
    path = root / "small.ics"
    escaped = title.replace(",", r"\,").replace(";", r"\;")
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "BEGIN:VEVENT", "UID:paper",
        "DTSTART;TZID=America/New_York:20260307T120000", "DURATION:P1D",
        "SUMMARY:" + escaped, r"DESCRIPTION:First\nSecond\\third", "END:VEVENT",
        "BEGIN:VEVENT", "UID:paper-clock", "DTSTART;TZID=America/New_York:20260307T120000",
        "DURATION:PT24H", "END:VEVENT", "BEGIN:VEVENT", "UID:paper-date",
        "DTSTART;VALUE=DATE:20261101", "END:VEVENT", "END:VCALENDAR", ""
    ])
    raw = body.encode()
    pos = raw.index("🟦".encode()) + 2
    path.write_bytes(raw[:pos] + b"\r\n\t" + raw[pos:])
    values = round_trip(root, [path], "America/New_York", ["2026-03-01", "2026-11-02"])
    assert values["paper"]["summary"] == title and values["paper"]["description"] == "First\nSecond\\third"
    assert values["paper"]["seconds"] == 23 * 3600
    assert values["paper-clock"]["seconds"] == 24 * 3600
    assert values["paper-date"]["seconds"] == 25 * 3600
    other = root / "other.ics"
    other.write_text(body)
    assert "duplicate output UID" in invoke("export", "2026-03-01", "2026-03-10", path, other, "--stamp", STAMP, fail=True)
    bad = [("END:VCALENDAR", "END:VEVENT"), ("UID:paper-clock", "UID:paper"),
           ("20260307T120000", "20260229T101212"), ("DURATION:PT24H", "DURATION:-PT24H"),
           ("America/New_York", "../localtime"), ("VERSION:2.0", "VERSION:2.0\r\nMETHOD:REPLY"),
           ("DURATION:P1D", "DURATION:P1D\r\nDTEND:20260309T150000Z")]
    for before, after in bad:
        path.write_text(body.replace(before, after))
        assert path.name in invoke("agenda", "2026-03-01", "2026-03-02", other, path, fail=True)
    for data in [b"VERSION:2.0\r\n\xff", raw.replace(b"paper-date", b"paper\x00date")]:
        path.write_bytes(data)
        invoke("check", path, fail=True)
    return len(values), len(bad) + 3


def main():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        n = examples(root)
        items, failures = edges(root)
        print(f"iCalendar: {n + items} events across JSON, CSV and iCalendar, {failures} rejected command inputs")


if __name__ == "__main__":
    main()
