from collections import Counter
from datetime import datetime
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import csv
import io

from planner import grid
from reference import invoke, query


def timestamp(raw):
    return int(datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp())


def measure(ranges, start, end):
    return sum(max(0, min(p["end"], end) - max(p["start"], start)) for p in ranges)


def breakdown(data, start, end):
    rows = []
    for row in data["rows"]:
        opened = measure(row["open"], start, end)
        free = measure(row["free"], start, end)
        preferred = measure(row["preferred"], start, end)
        rows.append((end - start - free, end - start - opened, opened - free, end - start - preferred))
    return rows


def enumerate_remedies(data, start, duration, quorum, counts):
    rows = breakdown(data, start, start + duration)
    roles = [row["member"]["role"] for row in data["rows"]]
    missing = {i for i, row in enumerate(rows) if row[0]}
    present = [i for i, role in enumerate(roles) if i not in missing and role != "resource"]
    outside = [rows[i][3] for i in present]
    required = {i for i in missing if roles[i] != "optional"}
    candidates = []
    for n in range(len(missing) + 1):
        for chosen in combinations(sorted(missing), n):
            if not required.issubset(chosen):
                continue
            if len(present) + sum(roles[i] != "resource" for i in chosen) < quorum:
                continue
            candidates.append((sum(rows[i][0] for i in chosen), max((rows[i][0] for i in chosen), default=0),
                               sum(rows[i][1] for i in chosen), chosen))
        if candidates:
            break
    for i, (gap, off, reserved, _) in enumerate(rows):
        counts[i]["available"] += not gap
        counts[i]["off_shift"] += off > 0
        counts[i]["reserved"] += reserved > 0
        counts[i]["sole_barrier"] += any(choice[-1] == (i,) for choice in candidates)
    total, worst, closed, indices = min(candidates)
    cost = (len(indices), total, worst, closed, -len(present), max(outside, default=0), sum(outside), start)
    return cost, indices, rows


def verify_intervals(item, data, rows, selected):
    indexes = {row["member"]["id"]: i for i, row in enumerate(data["rows"])}
    assert sorted(indexes[g["member"]["id"]] for g in item["barriers"]) == list(selected)
    for gap in item["barriers"]:
        i = indexes[gap["member"]["id"]]
        missing, off, reserved, _ = rows[i]
        assert [gap[k] for k in ("missing_seconds", "off_shift_seconds", "reserved_seconds")] == [missing, off, reserved]
        zone = ZoneInfo(gap["member"]["zone"])
        for name, total in [("off_shift", off), ("reserved", reserved)]:
            parts = gap[name]
            assert sum(p["seconds"] for p in parts) == total
            cursor = timestamp(item["slot"]["start_utc"])
            for part in parts:
                start, end = timestamp(part["start_utc"]), timestamp(part["end_utc"])
                assert cursor <= start < end <= timestamp(item["slot"]["end_utc"])
                assert part["start"] == datetime.fromtimestamp(start, zone).isoformat()
                assert part["end_exclusive"] == datetime.fromtimestamp(end, zone).isoformat()
                assert measure(data["rows"][i]["free"], start, end) == 0
                expected = end - start if name == "reserved" else 0
                assert measure(data["rows"][i]["open"], start, end) == expected
                cursor = end


def compare(first, end, path, minutes, quorum, step=15, hours=None):
    base = [first, end, path]
    data = query("planner", *base, "--durations", minutes, "--step", step)
    zone = ZoneInfo(data["zone"])
    args = ["why", *base, "--duration", minutes, "--quorum", quorum, "--step", step, "--limit", 20]
    if hours:
        args += ["--hours", f"{hours[0]:02}:00-{hours[1]:02}:00"]
    report = query(*args)
    counts = [Counter() for row in data["rows"]]
    options = []
    for start in grid(data):
        stop = start + minutes * 60
        if stop > data["window"]["end"]:
            continue
        if hours:
            local = datetime.fromtimestamp(start, zone)
            if local.hour < hours[0] or stop > local.replace(hour=hours[1], minute=0, second=0).timestamp():
                continue
        options.append(enumerate_remedies(data, start, minutes * 60, quorum, counts))
    assert report["considered"] == len(options)
    for member, reference in zip(report["members"], counts):
        assert all(member[k] == reference[k] for k in ["available", "off_shift", "reserved", "sole_barrier"])
    fits = sorted(option for option in options if not option[1])
    assert report["feasible"] == len(fits)
    expected = fits
    if not fits:
        groups = {}
        for choice in sorted(options):
            groups.setdefault(choice[1], choice)
        expected = list(groups.values())
    chosen = report["choices"]
    assert len(chosen) == min(len(expected), 20)
    rows = list(csv.DictReader(io.StringIO(invoke(*args, "--csv"))))
    assert len(rows) == len(chosen)
    for result, table, (cost, changed, details) in zip(chosen, rows, expected):
        assert timestamp(result["slot"]["start_utc"]) == cost[-1]
        assert timestamp(table["start_utc"]) == cost[-1]
        assert int(table["affected"]) == len(changed)
        assert result["missing_seconds"] == cost[1] and result["largest_gap_seconds"] == cost[2]
        assert result["available_people"] == -cost[4] and result["fit"] == (not changed)
        verify_intervals(result, data, details, changed)
    return len(options), len(chosen)


def main():
    with TemporaryDirectory() as temp:
        path = Path(temp) / "five.team"
        path.write_text("""team UTC Late shift
member a required UTC Team
hours MO 08:00-11:00
member b required UTC Desk
hours MO 10:30-15:30
member c optional UTC C
hours MO 07:45-10:45
member d optional UTC D
hours MO 11:15-16:00
member e optional UTC E
hours MO 09:00-11:30
member r resource UTC Bench
hours MO 09:15-10:15,10:45-11:30
""")
        workshop = "examples/workshop.team"
        cases = [
            ("2026-03-02", "2026-03-04", workshop, 45, 3),
            ("2026-03-05", "2026-03-06", workshop, 45, 2, 15, (14, 18)),
            ("2026-03-05", "2026-03-07", workshop, 90, 4, 17),
            ("2026-03-06", "2026-03-09", workshop, 120, 3, 10),
            ("2026-03-09", "2026-03-12", workshop, 70, 4, 7),
            ("2026-11-01", "2026-11-02", "examples/overnight.team", 45, 3),
            ("2026-03-08", "2026-03-09", "examples/overnight.team", 70, 3),
            *(("2026-03-02", "2026-03-03", path, 60, quorum, 5) for quorum in range(2, 6)),
        ]
        starts = reports = 0
        for case in cases:
            n, m = compare(*case)
            starts += n
            reports += m
        print(f"Diagnostics: {starts} starts checked by subset enumeration, {reports} gap reports")


if __name__ == "__main__":
    main()
