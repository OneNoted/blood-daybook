# Changelog

## 0.18.0

Daybook now builds with [Blood](https://blood-lang.org) itself, and a [web page](https://onenoted.github.io/blood-daybook/) finds a time for a team without installing anything.

New:

- On the page, pull at somebody's working hours, mark them busy or drop in their `.ics` file, and see at once when all can meet. A link holds the whole board.
- `busy TU,TH 12:00-13:00` in a team file takes the same hours out of every week.
- Calendars with ten years of appointments: up to 64 MiB and 200,000 events in a file, and 250,000 occurrences in a report.
- Calendars as Google Calendar, Apple Calendar, Outlook and Microsoft 365 export them: single dates of a series that is not in the file, first dates outside their rule, events that end when they start, `UNTIL` as a date, and clock rules from 1601 or with gaps in their history.
- `--help` for every command and option, and `--text` next to `--json` and `--csv`.
- Programs for Linux (x86-64 and arm64) and macOS (Apple silicon).

Changed:

- The planner and the calendar page are inside the program, so it writes them from any folder. In the planner, the same code that searches for times in the terminal now also runs in the browser.
- Error messages start with the file and the line, and say what was expected and what was found.
- `convert` repeats the requested time with seconds.
- Conflicts that begin at the same moment are listed in the order of the files.
- CSV cells are quoted only where they have to be.
- A time zone file without a rule for the years after its last change keeps the last offset. It was refused before.
- A date on which midnight comes twice is counted by date in all planning commands, as `agenda` and `capacity` did already.

Gone:

- The suffixes `u`, `g`, `z`, `s` and `w` in time zone rules, which are not part of POSIX.

## Earlier versions

- 0.17.0: free and booked time by day, week and month, and rules with numbered weeks.
- 0.16.0: events that repeat within a day.
- 0.15.0: a calendar page to browse and print offline.
- 0.14.0: separate appointments for a row of guests.
- 0.13.0: comparison of two versions of a calendar.
- 0.12.0: reasons why a meeting does not fit.
- 0.11.0: rotating meetings that share the bad hours.
- 0.10.0: the meeting planner as one web page.
- 0.9.0: time zones that come with a calendar file.
- 0.8.0: weekly meetings and tentative holds.
- 0.7.0: team files and ranked meeting times.
- 0.6.0: files with busy times and nothing else.
- 0.5.0: busy time, free time and conflicts.
- 0.4.0: repeating events, exceptions and moved appointments.
- 0.3.0: reading, searching and exporting `.ics` files.
- 0.2.0: named time zones and clock changes.
- 0.1.0: dates, ISO weeks and working days.
