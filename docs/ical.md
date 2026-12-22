# Calendar files

To inspect two versions of the same schedule, see [comparing calendar revisions](changes.md). For reservation-only documents, see [free/busy snapshots](freebusy.md). Use `check` to inspect one local UTF-8 iCalendar 2.0 document, then request a half-open date range. Daybook reads snapshots. It never follows a URL, fires an alarm, contacts an organizer or sends a reply.

```sh
mise run run -- check examples/press.ics --zone Europe/Stockholm
mise run run -- agenda 2026-03-07 2026-03-08 examples/press.ics examples/shift.ics --zone Europe/Stockholm
mise run run -- agenda 2026-03-01 2026-04-01 examples/press.ics --find roller --json
mise run run -- agenda 2026-11-01 2026-11-02 examples/shift.ics --zone America/New_York --csv
```

The agenda includes dates from `START` up to but excluding `END`. If an offset change takes a clock back across midnight, both parts of the repeated date are included. See the [midnight example](capacity.md#when-midnight-happens-twice). An event spanning the range keeps its original start and end. A point with no duration appears only at its start. The search compares lowercase substrings of summary, UID, location and description. `--busy` keeps positive-length opaque events, including tentative ones. Cancelled events only appear in the check counts. CSV quotes every field and can contain embedded line breaks. Treat imported text as data when opening CSV in a spreadsheet. Formula-like text is preserved.

To search, browse and print a day in a browser, build an [offline agenda](visual-agenda.md) with `--html FILE`.

## Reading times

- A `DATE` blocks whole days in the selected zone, by default UTC. The end date is exclusive. With no end it lasts one day.
- A floating `DATE-TIME` uses that same selected zone. A `TZID` chooses a named clock. A trailing `Z` specifies UTC. A timed event without an end or duration is a point.
- For an explicitly supplied ambiguous clock, take the first occurrence. Read a nonexistent time with the pre-change offset. A date starts at the first midnight, or at the transition when midnight is skipped.
- A timed `DTEND` gives exact elapsed seconds. With `DURATION`, weeks and days advance the calendar before hours, minutes and seconds advance elapsed time. Across a one-hour spring transition, `P1D` can mean 23 hours and `PT24H` still means 24.
- JSON `source` is a zero-based index into `sources` in file order. `start` and `end_exclusive` carry the display offset for timed events. `start_utc` and `end_utc` always carry the absolute endpoints. `seconds` is elapsed time. A repeated local clock can have two different UTC offsets.

## Saving a snapshot

```sh
mise run run -- export 2026-03-01 2026-04-01 examples/press.ics --zone Europe/Stockholm --stamp 2026-02-28T15:00Z > march.ics
mise run run -- check march.ics
```

Choose a separate output file. Shell redirection truncates its destination before the program runs. Use a UTC `--stamp` for the new snapshot. Its value becomes `DTSTAMP` on every event. Output uses CRLF and folds at 75 bytes, including the space on continuation lines. Timed events become UTC. Dates remain dates and follow the receiving calendar’s local clock. `UID`, `SEQUENCE`, status, transparency, summary, location and description survive. Duplicate output identifiers and empty exports fail. Two files can share a UID when displayed together. Daybook does not infer revisions across sources.

## Reader boundaries

The interchange subset follows [RFC 5545](https://www.rfc-editor.org/rfc/rfc5545.html). A file must have one `VCALENDAR`, `VERSION:2.0` and Gregorian dates. The reader accepts CRLF or LF, a starting UTF-8 BOM and missing `PRODID` or `DTSTAMP`. An explicit stamp must be UTC. Give each master event a unique nonblank UID and a DTSTART. No leap seconds. A matching [embedded zone](embedded.md) takes precedence within its calendar. Other `TZID` values refer to system clocks. Only snapshots and `METHOD:PUBLISH` are accepted. See [recurrence and exceptions](recurrence.md) for rule support, detached changes and flattened UIDs.

This is a lossy normalized export. Alarms, tasks, journals, embedded rules, URLs, attachments, access classifications, attendees, organizers and unrecognized fields are omitted. Use a separate copy for interchange. Summaries, locations and descriptions may contain sensitive text. Exporting with `--busy` still includes those fields.

Per file, allow up to 4 MiB, 100,000 logical lines, 32 KiB per unfolded line and 10,000 events. The agenda takes up to 32 files and 25,000 in-range occurrences before filtering. The export respects the single-file reader limits. Errors exit with status 2 and a diagnostic on standard error.
