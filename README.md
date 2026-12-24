# Daybook

Find a meeting time across time zones from working hours and `.ics` calendars, in the browser or on the command line.

[Try it live](https://onenoted.github.io/blood-daybook/) | [Docs](docs/README.md) | [Releases](https://github.com/OneNoted/blood-daybook/releases) | [![CI](https://github.com/OneNoted/blood-daybook/actions/workflows/ci.yml/badge.svg)](https://github.com/OneNoted/blood-daybook/actions/workflows/ci.yml)

[![The working hours of five people in Stockholm, Kolkata and New York on one board, with a ribbon through Tuesday 15:30, the first time that suits them all](docs/daybook.webp)](https://onenoted.github.io/blood-daybook/)

## What you can do with it

- **Find a time in the browser.** On [the board](https://onenoted.github.io/blood-daybook/), pull at the ends of somebody's day, mark them busy or drop in their `.ics` file. The ribbon moves to the first time that suits everyone. Nothing is uploaded.
- **Rank times for a team with real calendars.** `daybook suggest` reads a [team file](docs/teams.md) with hours, preferences, rooms and calendars, and puts the times first that most people can make at an hour they like.
- **Send others the choice.** `daybook planner` writes [one web page](https://onenoted.github.io/blood-daybook/planner/) that works offline, with every possible time and everybody's local clock.
- **Learn why nothing fits.** `daybook why` [names who is in the way](docs/diagnostics.md) at the closest times, and for how long.
- **Keep a weekly meeting fair.** `daybook weekly` finds [one time that holds](docs/weekly.md) through the clock changes, `daybook rotate` [shares the bad hours](docs/rotation.md).
- **Work with calendar files.** `agenda`, `free`, `conflicts`, `changes` and `capacity` [read `.ics` files](docs/ical.md) with repeating events, exceptions and time zones, and print text, JSON or CSV.

## Install

Open [the board](https://onenoted.github.io/blood-daybook/), there is nothing to install.

For the command line, download `daybook-linux-x86_64.tar.gz`, `daybook-linux-arm64.tar.gz` or `daybook-macos-arm64.tar.gz` from the [latest release](https://github.com/OneNoted/blood-daybook/releases/latest) and unpack it:

```sh
tar -xzf daybook-linux-x86_64.tar.gz
daybook/daybook --help
```

Or build it with [Blood](https://blood-lang.org) and Clang:

```sh
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh && sh install.sh
export PATH="$HOME/.blood/bin:$PATH"
git clone https://github.com/OneNoted/blood-daybook
cd blood-daybook
blood pkg update
mkdir -p build
blood build -o build/daybook
```

## A first session

[examples/five.team](examples/five.team) holds the five people from the picture. The first time for all of them in the week of 11 January:

```console
$ build/daybook suggest 2027-01-11 2027-01-18 examples/five.team --duration 45 --limit 1
Tide table  Europe/Stockholm  45m  quorum 5/5
Eligible starts: 12  shown: 1

1. 2027-01-12T15:30:00+01:00 to 2027-01-12T16:15:00+01:00  45m  5/5 people
   Outside preference  worst 0s  total 0s
   Astrid (required)  2027-01-12T15:30:00+01:00 to 2027-01-12T16:15:00+01:00
   Emil (required)  2027-01-12T15:30:00+01:00 to 2027-01-12T16:15:00+01:00
   Priya (required)  2027-01-12T20:00:00+05:30 to 2027-01-12T20:45:00+05:30
   Marcus (required)  2027-01-12T09:30:00-05:00 to 2027-01-12T10:15:00-05:00
   Dana (required)  2027-01-12T09:30:00-05:00 to 2027-01-12T10:15:00-05:00
```

An hour that comes twice, on the night New York leaves summer time:

```console
$ build/daybook convert 2024-11-03T01:30 America/New_York Europe/Stockholm --fold both
2024-11-03T05:30:00Z  Unix 1730611800
  2024-11-03T01:30:00-04:00  Sunday  America/New_York  EDT
  2024-11-03T06:30:00+01:00  Sunday  Europe/Stockholm  CET

2024-11-03T06:30:00Z  Unix 1730615400
  2024-11-03T01:30:00-05:00  Sunday  America/New_York  EST
  2024-11-03T07:30:00+01:00  Sunday  Europe/Stockholm  CET
```

A planner to send around, as one HTML file:

```console
$ build/daybook planner 2026-03-02 2026-03-30 examples/workshop.team --html build/planner.html
Saved build/planner.html (241910 bytes)
```

## How it works

Hours, bookings and preferences become spans of seconds on one line. Daybook intersects them, tries a start every 15 minutes in what is left, and ranks the starts: most people first, then the least time outside anybody's preferred hours, then the earliest.

If you want to read Blood, start in [daybook/time](daybook/time) and [daybook/zone](daybook/zone). Days, local times and spans have types of their own, and reading a local time answers `Once`, `Twice`, `Skipped` or `Unknown`, so no caller can forget the night the clocks change. The functions that open files say `needs { std.sys.Fs }` in their signature, and the compiler checks it. The rest of the library has no such line. That is why the terminal, the planner page and the board can share it: for the browser it is compiled to WebAssembly, and the board hands it an in-memory folder with the team file, the calendars and the time zones.

| Folder | What is in it |
| --- | --- |
| [daybook/](daybook) | The library: `time`, `zone`, `ical`, `recur`, `agenda`, `busy`, `team`, `planner` |
| [cli/](cli) | The 26 commands and their reports |
| [web/](web) | The planner and calendar pages that the program writes |
| [site/](site) | The board, built by `mise run site` |
| [tests/](tests) | Expected output, and the checks against Python and a browser |

`blood test` runs the tests. `mise run verify` compares 598 time zones at 38,272 moments with Python's `zoneinfo`, and 600 random recurrence rules with `dateutil`. It needs [uv](https://docs.astral.sh/uv/). `mise run test-site` uses the board in headless Chromium and needs [Bun](https://bun.sh).

## Limits

- Daybook reads and writes files. It does not log in to calendars, send invitations or book rooms.
- The board looks at one week, for up to twelve people. The command line searches up to 366 days for 32 people and rooms.
- It knows no public holidays. List closed days in a [work calendar](docs/calendar.md).
- `EXRULE` and changes to "this and all following events" are refused in calendar files.
- Time zones come from `/usr/share/zoneinfo`. Without it, only UTC and the zones inside a calendar file work.
- Blood is pre-alpha, and a new compiler can break the build.

## More

- [All guides](docs/README.md) and the [changelog](CHANGELOG.md)
- [Quarry](https://github.com/OneNoted/blood-quarry) runs SQL on CSV files, such as the ones Daybook prints.
- [Nightjar](https://github.com/OneNoted/blood-nightjar) plans the way to the meeting on a public transport timetable.
- [All programs in this collection](https://github.com/OneNoted/blood-transfusions-boogaloo)
