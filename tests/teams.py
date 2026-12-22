from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import argparse
import csv
import io

from availability import minutes, numeric, reported, runs, stamp
from reference import invoke, query

UTC = timezone.utc
DAYS = "MO,TU,WE,TH,FR,SA,SU"
ZONES = ["Europe/Stockholm", "America/New_York", "Europe/London", "Asia/Kathmandu", "Australia/Lord_Howe", "UTC"]
ROLES = ["required", "required", "optional", "optional", "resource"]


def clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def generate_member(rng, root, index, begin, n):
    key, role = f"member-{index}", ROLES[index]
    name = rng.choice(ZONES)
    zone = ZoneInfo(name)
    local = [(begin + minutes(i)).astimezone(zone) for i in range(n)]
    start, end = rng.randrange(0, 360, 15), rng.randrange(1100, 1441, 15)
    prefer = rng.randrange(120, 950, 30)
    before, after = rng.randrange(15), rng.randrange(15)
    path = root / f"{key}.ics"
    desc = [f'member {key} {role} {name} Desk, "{index}"', f"hours {DAYS} {clock(start)}-{clock(end)}",
            f"calendar {path.name}", f"buffer {before} {after}"]
    if role != "resource":
        desc += [f"prefer {DAYS} {clock(prefer)}-{clock(prefer + 360)}"]
    fields = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    busy = [False] * n
    for j in range(5):
        a = rng.randrange(-90, n)
        b = a + rng.randint(15, 140)
        fields += ["BEGIN:VEVENT", f"UID:personal-{index}-{j}", "DTSTART:" + stamp(begin + minutes(a)),
                   "DTEND:" + stamp(begin + minutes(b)), "SUMMARY:Private fixture event", "END:VEVENT"]
        for pos in range(max(a - before, 0), min(n, b + after)):
            busy[pos] = True
    path.write_text("\n".join(fields + ["END:VCALENDAR"]))
    local_minute = [d.hour * 60 + d.minute for d in local]
    opened = [start <= value < end for value in local_minute]
    free = [o and not b for o, b in zip(opened, busy)]
    preferred = [f and (role == "resource" or prefer <= m < prefer + 360) for f, m in zip(free, local_minute)]
    return desc, (zone, opened, free, preferred)


def search(trial, begin, n, zone, group, step, duration, quorum, overlap, distinct):
    results = []
    for pos in range(n - duration + 1):
        instant = begin + minutes(pos)
        local = instant.astimezone(zone)
        if (local.hour * 60 + local.minute) % step:
            continue
        take = slice(pos, pos + duration)
        present = []
        costs = []
        for role, (_, _, free, preferred) in zip(ROLES, group):
            if all(free[take]):
                present.append(True)
                if role != "resource":
                    costs.append(duration - sum(preferred[take]))
            elif role == "optional":
                present.append(False)
            else:
                break
        if len(present) == len(group) and len(costs) >= quorum:
            results.append((-len(costs), max(costs) * 60, sum(costs) * 60, pos, present, local.date()))
    chosen = []
    for result in sorted(results):
        if not overlap and any(abs(result[3] - prev[3]) < duration for prev in chosen):
            continue
        if distinct and any(result[5] == prev[5] for prev in chosen):
            continue
        chosen.append(result)
        if len(chosen) == 12:
            break
    assert trial["eligible"] == len(results)
    assert len(trial["choices"]) == len(chosen)
    for entry, (negative, worst, total, pos, present, _) in zip(trial["choices"], chosen):
        assert numeric(begin, entry["slot"]["start_utc"]) == pos
        assert numeric(begin, entry["slot"]["end_utc"]) == pos + duration
        assert (entry["people"], entry["worst_outside_seconds"], entry["total_outside_seconds"]) == (-negative, worst, total)
        assert [item["available"] for item in entry["attendance"]] == present
        for item, (clock, opened, free, preferred) in zip(entry["attendance"], group):
            assert (begin + minutes(pos)).astimezone(clock).isoformat() == item["local_start"]
            assert (begin + minutes(pos + duration)).astimezone(clock).isoformat() == item["local_end"]
            take = slice(pos, pos + duration)
            if not all(opened[take]):
                expected = "outside-hours"
            elif not all(free[take]):
                expected = "busy"
            elif not all(preferred[take]):
                expected = "outside-preference"
            else:
                expected = "available"
            assert expected == item["status"]
    return len(results), len(chosen)


def case(rng, index, root):
    name = ZONES[index % len(ZONES)]
    zone = ZoneInfo(name)
    first = date.fromisoformat(["2026-03-07", "2026-10-31", "2026-03-28", "2026-07-14", "2026-04-04"][index % 5])
    last = first + timedelta(days=3)
    begin, end = [datetime.combine(day, time(), zone).astimezone(UTC) for day in (first, last)]
    n = int((end - begin).total_seconds() // 60)
    data = [f"team {name} Shared study"]
    group = []
    for i in range(len(ROLES)):
        desc, member = generate_member(rng, root, i, begin, n)
        data += desc
        group.append(member)
    path = root / "study.team"
    path.write_text("\n".join(data))
    args = [first, last, path]
    shared = query("together", *args)
    assert "personal-" not in str(shared) and len(shared["members"]) == len(group)
    common_mask = [all(member[2][i] for member, role in zip(group, ROLES) if role != "optional") for i in range(n)]
    everyone_mask = [all(member[2][i] for member in group) for i in range(n)]
    assert reported(begin, shared) == runs(common_mask)
    assert shared["all_seconds"] == sum(everyone_mask) * 60
    for entry, (_, opened, free, preferred) in zip(shared["members"], group):
        assert entry["open_seconds"] == sum(opened) * 60
        assert entry["free_seconds"] == sum(free) * 60
        assert entry["preferred_free_seconds"] == sum(preferred) * 60
    step, length = rng.choice([7, 15, 20, 45, 70]), rng.choice([20, 45, 60, 75])
    quorum, overlap, distinct = rng.randint(2, 4), index % 2 == 0, index % 3 == 2
    options = ["--duration", length, "--quorum", quorum, "--limit", 12, "--step", step]
    if overlap:
        options += ["--overlap"]
    if distinct:
        options += ["--distinct-days"]
    trial = query("suggest", *args, *options)
    assert "Private fixture event" not in str(trial) and "personal-" not in str(trial)
    if index == 0:
        rows = list(csv.DictReader(io.StringIO(invoke("suggest", *args, *options, "--csv"))))
        assert len(rows) == len(group) * len(trial["choices"])
        for row in rows:
            assert row["member"] == f'Desk, "{row["id"][-1]}"'
    return search(trial, begin, n, zone, group, step, length, quorum, overlap, distinct)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=12)
    parser.add_argument("--seed", type=int, default=11437)
    args = parser.parse_args()
    if args.cases < 1:
        parser.error("--cases must be positive")
    rng = Random(args.seed)
    with TemporaryDirectory() as temp:
        results = [case(rng, i, Path(temp)) for i in range(args.cases)]
    eligible, shown = map(sum, zip(*results))
    print(f"Teams: {args.cases} rosters, {eligible} eligible meetings and {shown} ranked selections")


if __name__ == "__main__":
    main()
