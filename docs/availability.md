# Occupancy and openings

All three reports take a local date range `[START, END)` and a display zone, UTC by default. Floating times and whole-day dates follow the chosen zone. Name up to 32 calendar files, including [bounded free/busy snapshots](freebusy.md). `free` can also list operating hours without a calendar.

```sh
mise run run -- busy 2026-03-07 2026-03-08 examples/press.ics examples/shift.ics --zone Europe/Stockholm
mise run run -- conflicts 2026-03-07 2026-03-08 examples/press.ics examples/shift.ics --zone Europe/Stockholm --json
mise run run -- free 2026-03-07 2026-03-08 examples/press.ics examples/shift.ics --zone Europe/Stockholm --work examples/press.work --hours 09:00-12:00,13:00-19:00 --min 90 --before 15 --after 15
```

## What counts

A confirmed or tentative opaque event with positive duration blocks time. Use `--ignore-tentative` to release tentative holds. Transparent reminders, points and cancellations do not reserve time. `--before N` and `--after N` add 0 through 1,440 elapsed minutes to each blocking event. The query also reads events just outside the display range so a late finish can reserve time on the next day. Everything is clipped to the requested dates after adding buffers.

`busy` shows the union of occupied time, merging adjacent reservations. It reports no titles, calendar names, paths or UIDs. It still exposes the schedule and aggregate usage, including the peak number of simultaneous events, elapsed time with at least two active events, and time covered solely by tentative events. `--json` includes these totals. `--csv` contains just the merged ranges. All durations use actual elapsed seconds.

`conflicts` lists every pair of overlapping reservations, including two within a single file. Back-to-back appointments produce no pair unless a buffer causes a positive overlap. Times in this report include buffers. In JSON, `first` and `second` are zero-based indices into `events`. Each event’s `source` indexes the input files. `overlap.seconds` includes padding, while `actual_seconds` measures only the original events within the requested range. CSV carries source numbers, UIDs and recurrence keys. A query with more than 10,000 pairs fails. Use `busy` for a dense calendar.

## Work rules

For a breakdown of open time, overlaps, after-hours reservations and usable intervals by day, week or month, use [capacity](capacity.md).

By default `free` uses 09:00–17:00 Monday through Friday. Supply a [work calendar](calendar.md) to change weekdays and open or close individual dates. `--hours` accepts up to 16 comma-separated ranges of `HH:MM[:SS]-HH:MM[:SS]`. Split a day for a lunch break. Use `00:00-24:00` for a full day. Closing earlier than opening ends the shift on the following date. The opening date decides whether the whole shift runs. Closing Friday cancels the shift starting Friday, while the end of Thursday night’s shift still counts.

The result gives the available intervals after subtracting the union of blocked time. `--min` selects continuous windows of 1 through 10,080 minutes. By default every positive opening appears. `open_seconds` counts time on shift. `blocked_seconds` covers only the busy portion of those shifts. `free_seconds` includes short gaps. `usable_seconds` counts just the returned windows. These calculations cover up to ten years.

```sh
mise run run -- free 2026-11-01 2026-11-02 --work examples/watch.work --hours 01:15-01:45 --zone America/New_York --csv
```

This shift occurs twice. Each instant qualifies only when its local clock reads within the requested interval. The two half-hour openings stay separate. A spring shift entirely inside a skipped hour contributes nothing. Clock changes in the middle of a continuous opening can change its elapsed duration. The CSV and JSON formats carry local offsets and UTC labels so identical wall times stay distinguishable.
