from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import argparse
import csv
import io
import random

from reference import invoke, query

LOCATIONS = ["UTC", "Asia/Kolkata", "Europe/London", "Europe/Stockholm", "America/New_York", "America/Toronto"]
START = datetime(2026, 3, 9, 13, tzinfo=timezone.utc)
LENGTH = timedelta(minutes=25)


def stamp(value):
    return value.isoformat().replace("+00:00", "Z")


def clock(value):
    return value.strftime("%H:%M")


def interval(begin, end):
    return f"{clock(begin)}-{clock(end)}"


def build(rng):
    guests = rng.randrange(2, 9)
    grid = [START + i * timedelta(minutes=30) for i in range(rng.randrange(2, 9))]
    rows = ["team Europe/Stockholm Review day"]
    choices = {}
    loss = {}
    zones = {}
    roles = [("host", "required"), ("room", "resource"), ("editor", "required")]
    roles += [(f"g{i}", "optional") for i in range(guests)]
    for name, role in roles:
        zone = ZoneInfo(rng.choice(LOCATIONS))
        zones[name] = zone
        rows.append(f"member {name} {role} {zone} Paper, {name}")
        fraction = 0.9 if role != "optional" else rng.choice([0.3, 0.65, 1])
        choices[name] = {point for point in grid if rng.random() < fraction}
        ranges = [interval(t.astimezone(zone), (t + LENGTH).astimezone(zone)) for t in sorted(choices[name])]
        rows.append("hours MO " + ",".join(ranges) if ranges else "hours TU 08:00-13:00")
        if role == "resource":
            continue
        a = rng.choice(grid) + timedelta(minutes=rng.randint(-40, 35))
        b = a + timedelta(minutes=rng.randrange(15, 110))
        rows.append("prefer MO " + interval(a.astimezone(zone), b.astimezone(zone)))
        loss[name] = {point: int(LENGTH.total_seconds() - max(0, (min(b, point + LENGTH) - max(a, point)).total_seconds()))
                      for point in grid}
    common = sorted(choices["host"] & choices["editor"] & choices["room"])
    offers = {}
    for i in range(guests):
        name = f"g{i}"
        offers[name] = {
            k: loss[name][t] + loss["host"][t] + loss["editor"][t]
            for k, t in enumerate(common, start=1) if t in choices[name]
        }
    return "\n".join(rows) + "\n", common, offers, zones


def reference(offers):
    rows = list(offers.values())

    @lru_cache(None)
    def optimum(i, used):
        if i >= len(rows):
            return 0, 0, 0
        count, cost, positions = optimum(i + 1, used)
        best = count + 1, cost, positions
        for slot, price in rows[i].items():
            bit = 1 << (slot - 1)
            if not used & bit:
                count, cost, positions = optimum(i + 1, used | bit)
                best = min(best, (count, cost + price, positions + slot))
        return best

    return optimum(0, 0)


def compare(root, case):
    contents, grid, offers, zones = case
    roster = root / "desk.team"
    roster.write_text(contents)
    args = ["appointments", "2026-03-09", "2026-03-10", roster, "--duration", "25", "--turnaround", "5", "--step", "5"]
    report = query(*args)
    assert report["slots"] == len(grid) and report["guests"] == len(offers)
    objective = reference(offers)
    score = report["score"]
    assert objective == (score["unplaced"], score["outside"], score["positions"])
    occupied = {}
    served = {}
    for row in report["appointments"]:
        who = row["guest"]["member"]["id"]
        slot = row["position"]
        assert row["eligible"] == len(offers[who]) and slot in offers[who]
        assert row["outside_seconds"] == offers[who][slot]
        assert slot not in occupied and who not in served
        assert stamp(grid[slot - 1]) == row["slot"]["start_utc"]
        local = grid[slot - 1].astimezone(zones[who])
        assert local.isoformat() == row["guest"]["local_start"]
        assert all(staff["available"] for staff in row["staff"])
        occupied[slot] = who
        served[who] = slot
    assert list(occupied) == sorted(occupied)
    assert sum(occupied) == score["positions"]
    assert sum(offers[who][slot] for slot, who in occupied.items()) == score["outside"]
    assert len(report["waiting"]) == score["unplaced"]
    for row in report["waiting"]:
        who = row["guest"]["id"]
        assert who not in served and len(offers[who]) == row["eligible"]
        if not offers[who]:
            assert row["reason"] == "no-opening" and row["slots"] == []
            continue
        assert row["reason"] == "capacity"
        group = set(row["competing"])
        assert who in group and len(group) == len(row["competing"])
        possible = {slot for other in group for slot in offers[other]}
        assert len(possible) < len(group)
        assert [stamp(grid[s - 1]) for s in sorted(possible)] == [s["start_utc"] for s in row["slots"]]
        assert set(occupied[s] for s in possible) == group - {who}
    rows = list(csv.DictReader(io.StringIO(invoke(*args, "--csv"))))
    assert len(rows) == len(offers) and {r["id"] for r in rows} == set(offers)
    assert all(r["label"] == "Paper, " + r["id"] and int(r["eligible"]) == len(offers[r["id"]]) for r in rows)
    hold = [*args, "--hold", "1", "--uid", "local-visit", "--title", "Review", "--stamp", "2026-03-01T10:00Z"]
    if occupied:
        path = root / "times.ics"
        path.write_bytes(invoke(*hold, binary=True))
        events = query("agenda", "2026-03-09", "2026-03-10", path)["events"]
        assert [e["start_utc"] for e in events] == [stamp(grid[s - 1]) for s in occupied]
        assert all(e["status"] == "TENTATIVE" and e["seconds"] == 1500 for e in events)
    else:
        assert "no scheduled visits" in invoke(*hold, fail=True)
    return len(offers), len(occupied), sum(r["reason"] == "capacity" for r in report["waiting"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=14)
    parser.add_argument("--seed", type=int, default=6124)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    guests = appointments = groups = 0
    with TemporaryDirectory() as temp:
        for i in range(args.cases):
            case = build(rng)
            try:
                n, count, shortages = compare(Path(temp), case)
            except Exception:
                print(f"Seed {args.seed}, case {i}\n{case[0]}")
                raise
            guests += n
            appointments += count
            groups += shortages
    print(f"Appointments: {guests} guests, {appointments} optimal placements, {groups} capacity groups")


if __name__ == "__main__":
    main()
