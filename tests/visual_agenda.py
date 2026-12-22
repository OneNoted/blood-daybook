from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from itertools import accumulate
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import json

from availability import DAYS, stamp
from planner import OfflinePage
from reference import invoke, query

UTC = timezone.utc


def read(path):
    parser = OfflinePage()
    parser.feed(path.read_text())
    assert len(parser.scripts) == 2 and "connect-src 'none'" in parser.policy
    assert not any(token in parser.payload for token in ("<", "&", ">"))
    return json.loads(parser.payload)


def sheet(path, *args):
    message = invoke("agenda", *args, "--html", path, "--replace")
    assert str(path.stat().st_size) + " bytes" in message
    return read(path)


def synthetic(work, clock, label, rng):
    first = date.fromisoformat(label)
    zone = ZoneInfo(clock)
    midnights = [int(datetime.combine(first + timedelta(days=n), time(), zone).timestamp()) for n in range(4)]
    times = [(midnights[0] - 7200, midnights[-1] + 1), (midnights[1], midnights[1]),
             (midnights[0], midnights[1]), (midnights[1], midnights[-1])]
    for _ in range(45):
        a = rng.randrange(midnights[0], midnights[-1])
        times.append((a, a + rng.choice([0, 1, 3599, rng.randrange(1, 55000)])))
    events = {}
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    for i, (start, end) in enumerate(times):
        name = f"Visit {i}"
        events[name] = (start, end, i % 7 != 6 and start != end)
        lines += ["BEGIN:VEVENT", "UID:private-key-" + str(i), "SUMMARY:" + name,
                  "DTSTART:" + stamp(datetime.fromtimestamp(start, UTC))]
        if end > start:
            lines.append("DTEND:" + stamp(datetime.fromtimestamp(end, UTC)))
        if i % 7 == 6:
            lines.append("TRANSP:TRANSPARENT")
        if i % 5 == 4:
            lines.append("STATUS:TENTATIVE")
        lines.append("END:VEVENT")
    source = work / "private-name.ics"
    source.write_text("\n".join(lines + ["END:VCALENDAR"]))
    path = work / "board.html"
    args = [first, first + timedelta(days=3), source, "--zone", clock]
    board = sheet(path, *args)
    assert board["sources"] == ["Calendar 1"]
    assert "private-name" not in path.read_text() and "private-key-" not in path.read_text()
    assert len(board["days"]) == 3 and len(board["events"]) == len(events)
    assert set(events) == {event["title"] for event in board["events"]}
    parts = 0
    for i, row in enumerate(board["days"]):
        start, end = midnights[i:i + 2]
        day = first + timedelta(days=i)
        assert row["date"] == day.isoformat() and row["weekday"] == day.isoweekday()
        assert row["seconds"] == end - start
        previous = start
        for section in row["sections"]:
            a, b = section["span"]["start"], section["span"]["end"]
            assert previous == a < b
            for point in (a, b - 1):
                local = datetime.fromtimestamp(point, zone)
                assert local.date() == day and local.utcoffset().total_seconds() == section["offset"]
            previous = b
        assert previous == end
        expected = {}
        delta = [0] * (end - start + 1)
        for name, (a, b, busy) in events.items():
            left, right = max(a, start), min(b, end)
            if left < right or (start <= a < end and a == b):
                expected[name] = (left, right, a < start, b > end, busy)
                if busy:
                    delta[left - start] += 1
                    delta[right - start] -= 1
        counts = list(accumulate(delta))
        assert row["lanes"] == max(counts)
        assert row["busy_seconds"] == sum(map(bool, counts))
        overlap = list(accumulate((n > 1 for n in counts), initial=0))
        assert row["conflict_seconds"] == overlap[-1]
        ends = defaultdict(lambda: start)
        for part in row["parts"]:
            event = board["events"][part["event"]]
            a, b, before, after, busy = expected.pop(event["title"])
            assert part["span"] == {"start": a, "end": b}
            assert part["position"] == {"start": a - start, "end": b - start}
            assert (part["before"], part["after"]) == (before, after)
            assert event["busy"] == busy
            if busy:
                lane = part["lane"]
                assert 1 <= lane <= row["lanes"] and ends[lane] <= a
                assert part["conflict_seconds"] == overlap[b - start] - overlap[a - start]
                ends[lane] = b
            else:
                assert part["lane"] == 0 and not part["conflict_seconds"]
            parts += 1
        assert not expected
    return parts, midnights[-1] - midnights[0]


def labels_and_replacement(work):
    title = 'Read </ScRiPt><script>window.inserted=1</script> & @DATA@ @STYLE@ 雪'
    source = work / "book.ics"
    source.write_text(f"""BEGIN:VCALENDAR
VERSION:2.0
NAME:Quiet corner
BEGIN:VEVENT
UID:private-key
SUMMARY:{title}
LOCATION:Room 49
DESCRIPTION:Do not include
DTSTART:20260310T090000Z
DURATION:PT24M
END:VEVENT
END:VCALENDAR
""")
    args = ("2026-03-01", "2026-04-01", source)
    page = work / "book.html"
    detailed = sheet(page, *args, "--title", title)
    assert detailed["events"][0]["title"] == detailed["title"] == title
    assert detailed["events"][0]["location"] == "Room 49"
    assert detailed["sources"] == ["Quiet corner"]
    assert "Do not include" not in page.read_text() and "private-key" not in page.read_text()
    assert detailed["events"][0]["start"] == query("agenda", *args)["events"][0]["start"]
    masked = sheet(page, *args, "--mask")
    assert masked["days"] == detailed["days"] and masked["masked"]
    for label in [title, "Room 49", "Quiet corner", "inserted", "雪", "book.ics", "private-key"]:
        assert label not in page.read_text()
    snapshot = page.read_bytes()
    assert "--replace" in invoke("agenda", *args, "--html", page, fail=True)
    assert "--html" in invoke("agenda", *args, "--html", page, "--replace", "--json", fail=True)
    assert page.read_bytes() == snapshot
    assert not sheet(page, *args, "--find", "absent")["events"]
    regular = ("2026-03-01", "2026-04-13", "examples/spring-fair.ics", "examples/workshops.ics",
               "examples/reading-final.ics", "examples/reading-desk.ics", "--zone", "Europe/Stockholm")
    events = sheet(page, *regular, "--busy")["events"]
    assert all(item["busy"] for item in events)
    assert len(events) == len(query("agenda", *regular, "--busy")["events"])


def main():
    rng = Random(299301)
    with TemporaryDirectory() as temp:
        work = Path(temp)
        cases = [synthetic(work, clock, label, rng) for clock, label in DAYS]
        labels_and_replacement(work)
        parts, seconds = (sum(group) for group in zip(*cases))
        print(f"Visual agenda: {parts} daily segments, {seconds} one-second samples, {len(cases)} time windows")


if __name__ == "__main__":
    main()
