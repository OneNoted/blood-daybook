# Exchanging availability

Use `freebusy` to write an iCalendar availability snapshot on standard output. It does not send anything. Choose a new public identifier and an explicit UTC creation time. Redirect to a distinct file and inspect the contents before sharing it.

```sh
mise run run -- freebusy 2026-03-01 2026-04-02 examples/press.ics examples/shift.ics --zone Europe/Stockholm --stamp 2026-02-28T15:00Z --uid studio-march --round 15 --hide-gaps 30 > openings.ics
mise run run -- check openings.ics
mise run run -- free 2026-03-07 2026-03-08 openings.ics examples/bench.ics --zone Europe/Stockholm --work examples/press.work --min 30
```

Output contains one `VFREEBUSY`, an explicit coverage window in UTC, the supplied UID and timestamp, and sorted merged periods. The writer does not copy file names, calendar labels, event UIDs, descriptions, people, rooms, URLs, alarms or recurrence rules. Times and scheduling patterns remain visible. Choose a UID that does not itself disclose anything sensitive. For a refreshed version of the same snapshot use the same public UID and a new stamp.

## Choosing the level of detail

The default writes one class of busy time for every blocking event. The [occupancy options](availability.md) apply before any rounding. `--before` and `--after` add elapsed minutes. `--ignore-tentative` omits tentative holds entirely. Working hours never limit the report. An all-day reservation can cover a 23-hour or 25-hour date.

- `--round N` rounds starts down and ends up on an elapsed UTC grid anchored at the Unix epoch. Values from 1 to 1,440 minutes are supported. Padded events must intersect the window first. Results stay within the declared coverage.
- `--hide-gaps N` fills internal gaps shorter than N minutes after rounding. A gap of exactly N minutes remains free. The first and last free stretches are unaffected.
- `--keep-tentative` distinguishes tentative-only periods. Confirmed periods take precedence after rounding. Use this without `--ignore-tentative` and `--hide-gaps`.

## Reading snapshots

```sh
mise run run -- check examples/bench.ics --json
mise run run -- busy 2026-03-07 2026-03-08 examples/bench.ics
mise run run -- conflicts 2026-03-06 2026-03-07 examples/bench.ics examples/press.ics
```

The input format is a bounded subset of [RFC 5545 free/busy data](https://www.rfc-editor.org/rfc/rfc5545.html#section-3.6.4). Supply one `VFREEBUSY` per file, separate from event files. Use UID, UTC DTSTAMP and an explicit UTC DTSTART and DTEND. The snapshot describes all reservations between those endpoints. An empty list means free throughout. A period uses a UTC start followed by `/` and a later UTC end or positive duration. All periods must lie inside the coverage window.

When types overlap, `BUSY-UNAVAILABLE` takes priority over `BUSY`, then `BUSY-TENTATIVE`. Unknown types block time. `FREE` is informational and cannot cancel a reservation. The three duration counts in `check` are disjoint. A file can contain up to 25,000 periods. Mixed events and reports, nested components and recurrence rules in reports are rejected.

`busy`, `free`, `conflicts` and `freebusy` accept these files. `agenda` and `export` require events. Coverage must span the complete requested horizon plus any time needed for buffers. A ten-minute recovery period means the input must cover ten minutes before the query too. A preparation period requires coverage beyond the end. Consider supplying an extra day on either side.

A report represents a single source. Overlapping periods and padded reservations within that source contribute one layer of occupancy. A conflict with another source identifies the public UID and a period key. Its actual seconds count only the intersections of the original reservations, even if a buffer merged several of them.
