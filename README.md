# Daybook

Daybook is a local calendar planner written in Blood. Combine iCalendar schedules, find a meeting across time zones, compare clocks or plan a deadline.

## Build

Install [mise](https://mise.jdx.dev/) and review [mise.toml](mise.toml). Mise builds the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter once and shares it between projects.

```sh
mise trust
mise install
mise run test
mise run run -- --help
```

## Try the offline calendars

```sh
mise run demo
```

Open either file in a browser. Each works offline, and the demo command replaces both files on each run.

- `build/reading-room.html` shows a [spring print fair](docs/visual-agenda.md). Search workshops, check overlapping bookings and print a daily program.
- `build/daybook.html` is a [meeting planner](docs/planner.md) for four weeks of print shop shifts. Switch local clocks, change the meeting length and download a tentative hold.

## Arrange a handover

```sh
mise run run -- roster examples/press.team
mise run run -- suggest 2026-03-09 2026-03-14 examples/press.team --duration 45 --limit 1
```

The first choice is Monday at 15:00 in Stockholm, 10:00 in New York and 14:00 in London. The room is available and all three people are within preferred hours.

## Compare schedules

```sh
mise run run -- check examples/press.ics
mise run run -- agenda 2026-03-07 2026-03-08 examples/press.ics examples/shift.ics --zone Europe/Stockholm --busy
```

The two local files describe a fictional print shop and courier relay. Four events occupy time on March 7. The end date is exclusive.

## Check a date

```sh
mise run run -- date 2021-01-01 --json
mise run run -- date 2024-03-01 --add -1
```

The first day of 2021 belonged to ISO week 53 of 2020. Subtracting a day from the first of March in 2024 yields Thursday, February 29. The calculator uses the proleptic Gregorian calendar from 0001 through 9999. Unix day zero is 1970-01-01.

## Compare clocks

```sh
mise run run -- convert 2024-11-03T01:30 America/New_York Europe/Stockholm --fold both
mise run run -- transitions Australia/Lord_Howe 2050
```

The two occurrences of 01:30 in New York map to 06:30 and 07:30 in Stockholm. Named clocks use the system zone database at `/usr/share/zoneinfo`. UTC is built in.

## Plan a deadline

```sh
mise run run -- month 2026-03 --work examples/press.work
mise run run -- move 2026-03-05 1 --work examples/press.work
mise run run -- span 2026-03-01 2026-04-01 --work examples/press.work
```

The print shop closes for a delivery on Friday and opens for an event on Saturday. Its next working day after Thursday is March 7. The month has 21 working days.

## Recurring visits

```sh
mise run run -- agenda 2026-03-01 2026-04-03 examples/edits.ics --zone Europe/Stockholm
```

The clinic moves a visit into April and adds a two-hour Saturday session. JSON and CSV keep each original occurrence key. The [stewards’ schedule](examples/stewards.ics) shows how to repeat visits within an hour.

## Find a free interval

```sh
mise run run -- free 2026-03-07 2026-03-08 examples/press.ics examples/shift.ics --zone Europe/Stockholm --work examples/press.work --hours 09:00-12:00,13:00-19:00 --min 90 --before 15 --after 15
```

With a quarter hour reserved on both sides of each appointment, the only continuous 90-minute opening is 15:15 to 16:45.

## Share reserved times

```sh
mise run run -- freebusy 2026-03-07 2026-03-08 examples/press.ics --uid unavailable-07 --stamp 2026-03-01T09:00Z --round 30 --hide-gaps 45
```

This writes a bounded availability file to standard output. Only the reserved times and the new public metadata travel with it.

## Plan several weeks

```sh
mise run run -- weekly 2026-03-02 2026-04-06 examples/edition.team --duration 45 --max-missed 1 --limit 1
```

Four Monday meetings fit. The report shows the one closure and the UTC shift after the European clock change.

## Share inconvenient hours

```sh
mise run run -- rotate 2026-02-23 2026-04-06 examples/rotation.team --duration 60
```

The room is available at different times each week. Both optional guests attend three meetings. Each required desk spends three hours outside preferred times.

## Explain a missing opening

```sh
mise run run -- why 2026-03-05 2026-03-06 examples/workshop.team --duration 45 --hours 14:00-18:00 --limit 2
```

All 14 starts are blocked. The closest one needs 20 minutes of Dispatch’s time. The report distinguishes booked time from a closed shift.

## Review a revised calendar

```sh
mise run run -- changes 2026-03-27 2026-03-31 examples/reading-draft.ics examples/reading-final.ics --zone Europe/Stockholm --against examples/reading-desk.ics
```

The revised program takes half an hour less but introduces a conflict between a tour and a slide presentation.

## Schedule separate visits

```sh
mise run run -- appointments 2026-03-02 2026-03-04 examples/consult.team --duration 25 --turnaround 5
```

The print tutor can see all eight guests in two days. The report gives each visitor’s local time and accounts for the shared viewing table.

## Measure the working week

```sh
mise run run -- capacity 2026-12-23 2027-01-09 examples/inventory.ics --zone Europe/Stockholm --min 90
```

Monday’s two inventory checks overlap by half an hour. Week 53 has 37 hours and 45 minutes of usable shift time left.

## Guides

- [Daily, weekly and monthly capacity](docs/capacity.md)
- [Visual agendas and printable daily schedules](docs/visual-agenda.md)
- [Separate guest appointments and capacity](docs/appointments.md)
- [Calendar revision and conflict changes](docs/changes.md)
- [Diagnosing unavailable meeting times](docs/diagnostics.md)
- [Flexible weekly rotations](docs/rotation.md)
- [Offline meeting planner](docs/planner.md)
- [Clocks supplied by calendar files](docs/embedded.md)
- [Weekly meetings and tentative holds](docs/weekly.md)
- [Team schedules and ranked meetings](docs/teams.md)
- [Exchanging free/busy files](docs/freebusy.md)
- [Free intervals, occupancy and conflicts](docs/availability.md)
- [Series, exceptions and moved appointments](docs/recurrence.md)
- [Reading, searching and exporting iCalendar files](docs/ical.md)
- [Local clocks, gaps, folds and transitions](docs/zones.md)
- [Gregorian dates, ISO weeks and working calendars](docs/calendar.md)

## Releases

- [Capacity and numbered weeks in v0.17.0](docs/releases/v0.17.0.md)
- [Intraday recurrences in v0.16.0](docs/releases/v0.16.0.md)
- [Offline visual agendas in v0.15.0](docs/releases/v0.15.0.md)
- [One-to-one appointments in v0.14.0](docs/releases/v0.14.0.md)
- [Calendar comparison in v0.13.0](docs/releases/v0.13.0.md)
- [Meeting diagnostics in v0.12.0](docs/releases/v0.12.0.md)
- [Balanced meeting rotations in v0.11.0](docs/releases/v0.11.0.md)
- [Offline meeting planner in v0.10.0](docs/releases/v0.10.0.md)
- [Embedded calendar clocks in v0.9.0](docs/releases/v0.9.0.md)
- [Weekly scheduling and calendar holds in v0.8.0](docs/releases/v0.8.0.md)
- [Local team scheduling in v0.7.0](docs/releases/v0.7.0.md)
- [Free/busy exchange in v0.6.0](docs/releases/v0.6.0.md)
- [Occupancy and working hours in v0.5.0](docs/releases/v0.5.0.md)
- [Recurring appointments and exceptions in v0.4.0](docs/releases/v0.4.0.md)
- [Calendar snapshots and combined agendas in v0.3.0](docs/releases/v0.3.0.md)
- [Named time zones in v0.2.0](docs/releases/v0.2.0.md)
- [Date and deadline calculations in v0.1.0](docs/releases/v0.1.0.md)

Run `mise run test` for the native suite or `mise run verify` to include independent Python 3.10+ checks. The optional `mise run test-demo` adds Node.js and Chromium checks for the two offline pages.
