from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import re

from reference import invoke, query

UTC = timezone.utc
TOKEN = "fixture-reserved-token"
STAMP = "2026-03-01T10:00:00Z"


def compact(instant):
    return datetime.fromtimestamp(instant, UTC).strftime("%Y%m%dT%H%M%SZ")


def parse(raw):
    return int(datetime.strptime(raw, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC).timestamp())


def schedule(path, rng, low, high):
    events = []
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "NAME:" + TOKEN]
    for index in range(22):
        start = rng.randint(low - 1200, high + 1200)
        end = start + rng.randint(1, 4200)
        tentative = bool(rng.getrandbits(1))
        lines.extend(["BEGIN:VEVENT", f"UID:{TOKEN}-{index}", "SUMMARY:" + TOKEN, "DESCRIPTION:" + TOKEN,
                      "LOCATION:" + TOKEN, "DTSTART:" + compact(start), "DTEND:" + compact(end),
                      "STATUS:" + ("TENTATIVE" if tentative else "CONFIRMED"), "END:VEVENT"])
        events.append((start, end, tentative))
    path.write_text("\n".join(lines + ["END:VCALENDAR"]))
    return events


def expected(events, low, high, step, threshold, keep):
    mask = bytearray(high - low)
    for begin, end, tentative in events:
        a, b = max(low, begin - 180), min(high, end + 420)
        if b <= a:
            continue
        a = max(low, a // step * step)
        b = min(high, -(-b // step) * step)
        for i in range(a - low, b - low):
            mask[i] = max(mask[i], 1 if keep and tentative else 2)
    if threshold:
        for gap in re.finditer(rb"(?<=\x02)\x00+(?=\x02)", mask):
            if gap.end() - gap.start() < threshold:
                mask[gap.start():gap.end()] = bytes([2]) * (gap.end() - gap.start())
    return [(low + match.start(), low + match.end(), match.group()[0] == 1)
            for match in re.finditer(rb"\x01+|\x02+", mask)]


def read_wire(data, low, high):
    assert data.endswith(b"END:VCALENDAR\r\n")
    assert max(map(len, data.split(b"\r\n"))) <= 75 and TOKEN.encode() not in data
    text = data.replace(b"\r\n ", b"").decode()
    fields = text.split("\r\n")[:-1]
    assert fields[:8] == ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Local//Calendar Exchange 1.0//EN",
                          "CALSCALE:GREGORIAN", "BEGIN:VFREEBUSY", "UID:public-slot", "DTSTAMP:20260301T100000Z",
                          "DTSTART:" + compact(low)]
    assert fields[8] == "DTEND:" + compact(high)
    assert fields[-2:] == ["END:VFREEBUSY", "END:VCALENDAR"]
    rows = []
    for row in fields[9:-2]:
        head, rest = row.split(":")
        assert head in ("FREEBUSY", "FREEBUSY;FBTYPE=BUSY-TENTATIVE")
        a, b = map(parse, rest.split("/"))
        assert low <= a < b <= high
        rows.append((a, b, ";" in head))
    return rows


def exercise(root, rng, clock, label):
    zone = ZoneInfo(clock)
    first = date.fromisoformat(label)
    last = first + timedelta(days=1)
    low, high = [int(datetime.combine(day, time(), zone).timestamp()) for day in (first, last)]
    source, target = root / "reservations.ics", root / "availability.ics"
    events = schedule(source, rng, low, high)
    count = 0
    for step, gap, keep in [(1, 0, False), (900, 600, False), (1200, 0, True), (420, 0, True)]:
        flags = ["--round", step // 60] if step > 1 else []
        if gap:
            flags += ["--hide-gaps", gap // 60]
        if keep:
            flags += ["--keep-tentative"]
        wire = invoke("freebusy", first, last, source, "--zone", clock, "--before", 3, "--after", 7,
                      "--stamp", STAMP, "--uid", "public-slot", *flags, binary=True)
        wanted = expected(events, low, high, step, gap, keep)
        assert wanted == read_wire(wire, low, high)
        target.write_bytes(wire)
        report = query("busy", first, last, target, "--zone", clock)
        assert report["busy_seconds"] == sum(b - a for a, b, _ in wanted)
        assert report["tentative_only_seconds"] == sum(b - a for a, b, t in wanted if t)
        assert report["simultaneous_seconds"] == 0
        count += len(wanted)
    assert "coverage" in invoke("busy", first, last, target, "--zone", clock, "--after", 1, fail=True)
    return count


def main():
    rng = Random(9348)
    cases = [("America/New_York", "2026-03-08"), ("America/New_York", "2026-11-01"),
             ("Australia/Lord_Howe", "2026-04-05"), ("Asia/Kathmandu", "2026-03-06"), ("UTC", "1969-12-29")]
    with TemporaryDirectory() as folder:
        count = sum(exercise(Path(folder), rng, *case) for case in cases)
    print(f"Free/busy: {len(cases) * 4} snapshots, {count} periods checked at one-second resolution")


if __name__ == "__main__":
    main()
