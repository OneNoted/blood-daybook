# Capacity by date

Use `capacity` to measure how much working time is taken, how much is still useful and whether work spills outside the scheduled hours. To list exact openings, use [free](availability.md).

```sh
mise run run -- capacity 2026-12-23 2027-01-09 examples/inventory.ics --zone Europe/Stockholm --min 90
```

The inventory team has three workdays in the first partial week and five in each of the next two. Week 53 includes two Monday appointments. Counting paper boxes runs from 09:00 to 11:00. Checking the extra ledger starts at 10:30 and ends at 11:15. The work occupies two hours and 15 minutes. Half an hour has two simultaneous commitments. That leaves 37 hours and 45 minutes for other work in the week.

## Choose a calendar

The start date is included and the end date is excluded. Without files the report describes the scheduled shifts alone. Supply local iCalendar files, [free/busy snapshots](freebusy.md) or both to include reservations. Each free/busy file must cover the query and the buffers.

The [working hours and occupancy controls](availability.md) are shared with `free`. The defaults are 09:00–17:00 Monday to Friday in UTC. Use `--work` for other working days, `--hours` for one or more shifts and `--zone` for the local calendar. `--before` and `--after` add elapsed minutes to reservations. `--ignore-tentative` removes provisional holds. The calculations cover up to ten years.

```sh
mise run run -- capacity 2026-03-01 2026-04-01 examples/bench.ics examples/press.ics --work examples/press.work --by week --week-start SU --csv
mise run run -- capacity 2026-10-30 2026-11-03 --zone America/New_York --work examples/watch.work --hours 22:00-03:00 --by day --min 300 --json
```

`--by` accepts `day`, `week` or `month`. Weeks start on Monday unless you supply `--week-start` with a weekday code from `MO` through `SU`. The first numbered week contains January 4. With a custom start, the labels follow that same rule on the new boundary. Partial periods have an asterisk in text and `partial: true` in JSON. A skipped date inside the selected range still appears in a daily report with zero elapsed time.

## Interpret the results

The minimum opening is applied once to each continuous free interval inside the whole query. In the overnight example, a qualifying five-hour shift contributes two hours to its first day and three to the next. The shift through the autumn clock change lasts six elapsed hours. A partial shift cut off at the very beginning or end of the report might be too short to qualify.

| Field | Meaning |
| --- | --- |
| `elapsed_seconds` | Time in the local date range, including changes in UTC offset |
| `open_seconds` | Time inside scheduled shifts |
| `blocked_seconds` | Time both scheduled and reserved |
| `free_seconds` | Open time minus blocked time, including short gaps |
| `usable_seconds` | Free time belonging to an opening at least `--min` minutes long |
| `longest_free_seconds` | Longest uninterrupted opening within this row, regardless of `--min` |
| `busy_seconds` | Reserved time anywhere in the row, counting overlap once |
| `outside_seconds` | Reserved time outside shifts |
| `simultaneous_seconds` | Time with two or more reservations |
| `tentative_only_seconds` | Time occupied solely by tentative holds |
| `peak_events` | Highest simultaneous reservation count |

`--json` includes both a total and the periods. `--csv` contains the periods alone. Sum the durations except for `longest_free_seconds`. A continuous opening can span multiple rows, so use the JSON total to find the longest opening across the whole report. For `peak_events` take the maximum. Outputs reveal schedules and usage but contain no calendar labels, appointment titles or UIDs.

## When midnight happens twice

```sh
mise run run -- capacity 2009-10-31 2009-11-02 examples/midnight.ics --zone America/St_Johns --work examples/watch.work --hours 23:15-23:45 --by day
```

In this clock history, the first minute of November was followed by another 59 minutes of October. The two 23:15 inspections belong to October 31. That date gets two half-hour shifts and two separate reservations. A gap through a different date breaks the longest free interval in a single-day report. Reporting across both dates can still show a continuous opening in the total.
