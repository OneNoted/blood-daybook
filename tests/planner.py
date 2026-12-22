from datetime import datetime, date, time, timedelta
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import json

from reference import invoke, query


class OfflinePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.reading = False
        self.payload = ""
        self.policy = ""

    def handle_starttag(self, name, attrs):
        values = dict(attrs)
        assert not any(key in values for key in ["src", "srcset", "action", "poster"])
        assert "href" not in values or values["href"].startswith("#")
        if name == "meta" and values.get("http-equiv") == "Content-Security-Policy":
            self.policy = values["content"]
        if name == "script":
            self.scripts.append(attrs)
            self.reading = values.get("id") == "data"
        assert name not in ("iframe", "embed", "object")

    def handle_data(self, text):
        if self.reading:
            self.payload += text

    def handle_endtag(self, name):
        if name == "script":
            self.reading = False


def length(parts):
    return sum(p["end"] - p["start"] for p in parts)


def inside(parts, a, b):
    return any(p["start"] <= a < b <= p["end"] for p in parts)


def cost(row, a, b):
    return b - a - sum(max(0, min(p["end"], b) - max(p["start"], a)) for p in row["preferred"])


def grid(data):
    clock = ZoneInfo(data["zone"])
    a, b = data["window"]["start"], data["window"]["end"]
    first = datetime.fromtimestamp(a, clock).date()
    last = datetime.fromtimestamp(b - 1, clock).date()
    points = set()
    for delta in range(1 + (last - first).days):
        start = datetime.combine(first + timedelta(days=delta), time())
        for seconds in range(0, 86400, data["step"]):
            wall = start + timedelta(seconds=seconds)
            for fold in (0, 1):
                t = int(wall.replace(tzinfo=clock, fold=fold).timestamp())
                if a <= t < b and datetime.fromtimestamp(t, clock).replace(tzinfo=None) == wall:
                    points.add(t)
    return points


def compare_menu(data):
    points = grid(data)
    count = 0
    for menu in data["slots"]:
        expected = []
        for start in points:
            end = start + menu["duration"]
            available = [row for row in data["rows"] if inside(row["free"], start, end)]
            if any(row not in available and row["member"]["role"] != "optional" for row in data["rows"]):
                continue
            participants = [row for row in available if row["member"]["role"] != "resource"]
            penalties = [cost(row, start, end) for row in participants]
            expected.append((-len(participants), max(penalties), sum(penalties), start, end))
        actual = [(-c["people"], c["worst"], c["total"], c["span"]["start"], c["span"]["end"]) for c in menu["choices"]]
        assert sorted(expected) == actual, (menu["duration"], len(expected), len(actual))
        count += len(actual)
    return count


def compare_clocks(data):
    start, end = data["window"]["start"], data["window"]["end"]
    tests = 0
    for clock in data["clocks"]:
        zone = ZoneInfo(clock["name"])
        cursor = start
        for section in clock["sections"]:
            lo, hi = section["span"]["start"], section["span"]["end"]
            assert cursor == lo < hi
            for point in (lo, hi - 1, (lo + hi) // 2):
                assert section["offset"] == datetime.fromtimestamp(point, zone).utcoffset().total_seconds()
                tests += 1
            cursor = hi
        assert cursor == end + 1
        cursor = clock["days"][0]["start"]
        assert cursor <= start
        for day in clock["days"]:
            assert cursor == day["start"] < day["end"]
            civil = date.fromisoformat(day["date"])
            assert day["weekday"] == civil.isoweekday()
            for point in (cursor, day["end"] - 1):
                assert datetime.fromtimestamp(point, zone).date() == civil
                tests += 1
            cursor = day["end"]
        assert cursor >= end
    return tests


def compare(path, *args):
    data = query("planner", *args)
    assert invoke("planner", *args, "--html", path, "--replace").startswith("Saved ")
    page = OfflinePage()
    page.feed(path.read_text())
    assert len(page.scripts) == 3 and "connect-src 'none'" in page.policy and "default-src 'none'" in page.policy
    assert json.loads(page.payload) == data
    assert "<" not in page.payload and "&" not in page.payload and ">" not in page.payload
    for name in (".team", ".ics", "paper-plan", "Production desk", "Carrier desk", "private place"):
        assert name not in page.payload
    for row in data["rows"]:
        assert set(row) == {"member", "open", "free", "preferred"}
        assert length(row["preferred"]) <= length(row["free"]) <= length(row["open"])
    return compare_menu(data), compare_clocks(data)


def main():
    choices = checks = 0
    with TemporaryDirectory() as temp:
        root = Path(temp)
        output = root / "daybook.html"
        label = 'A&B "</ScRiPt><script>1</script> @MODEL@ <img src=x> 雪'
        team = root / "private.team"
        team.write_text(f"""team Australia/Lord_Howe {label}
member a required Australia/Lord_Howe {label}
hours MO,TU,WE,TH,FR,SA,SU 00:00-11:00
prefer SA,SU 01:00-03:00
member b optional Asia/Kathmandu Remote
hours MO,TU,WE,TH,FR,SA,SU 16:00-06:00
member c resource Pacific/Apia Space
hours MO,TU,WE,TH,FR,SA,SU 08:00-05:00
""")
        regular = ("2026-03-02", "2026-03-30", "examples/workshop.team")
        spring = ("2026-03-08", "2026-03-09", "examples/overnight.team", "--step", 30)
        fall = ("2026-11-01", "2026-11-02", "examples/overnight.team", "--step", 15)
        for args in [
            regular, spring, fall,
            ("2026-04-04", "2026-04-07", team, "--step", 17, "--durations", "7,31,173"),
            ("2026-10-03", "2026-10-05", team, "--step", 9),
            ("2011-12-28", "2012-01-03", team, "--zone", "Pacific/Apia", "--step", 45),
            ("1901-02-01", "1901-02-03", team, "--zone", "Asia/Kathmandu", "--step", 37),
        ]:
            n, m = compare(output, *args)
            choices += n
            checks += m
        assert label not in output.read_text()
        assert label == query("planner", *args)["team"]
        contents = output.read_bytes()
        assert "--replace" in invoke("planner", *regular, "--html", output, fail=True)
        assert output.read_bytes() == contents
        invoke("planner", *args, "--html", output, "--replace")
        assert output.read_bytes() == contents
        assert "cannot write" in invoke("planner", *spring, "--html", root / "absent/test.html", fail=True)
        team.write_text("team UTC Dense\nmember a required UTC Shift\nhours MO,TU,WE,TH,FR,SA,SU 00:00-24:00\n")
        assert "too many planner starts" in invoke("planner", "2026-03-01", "2026-03-04", team,
                                                     "--step", 1, "--html", output, "--replace", fail=True)
        assert output.read_bytes() == contents
    print(f"Planner: {choices} re-ranked starts, {checks} clock samples, 7 offline exports")


if __name__ == "__main__":
    main()
