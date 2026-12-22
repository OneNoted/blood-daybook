# Comparing calendar revisions

`changes` compares two independent snapshots over a half-open date range. The first file is the baseline. The second is the proposed replacement. The command never chooses a winner or edits a file.

```sh
mise run run -- changes 2026-03-27 2026-03-31 examples/reading-draft.ics examples/reading-final.ics --zone Europe/Stockholm --against examples/reading-desk.ics
```

The fictional reading room moves Saturday’s tour from 10:00 to 11:30, changes its entrance and extends a slide presentation. It cancels Sunday’s tour, updates an all-day notice and adds a tentative afternoon reading. A Friday key pickup disappears. Two unchanged tours and a reminder survive the revision.

## Identify a visit

The calendar reader expands each file separately. Standalone appointments match by their exact UID. [Recurring appointments](recurrence.md) match by the pair of UID and original occurrence key. A detached replacement can move a meeting and retain its identity. Moving the anchor of a series can change many keys. Renaming a UID also creates a different identity. No title matching or fuzzy pairing takes place.

Only visits visible in the selected window enter the comparison. A visit can leave because of cancellation, a changed recurrence rule, a move out of the window or removal from the file. The report calls it `left` in each case. The inverse is `entered`. Expand the window to see both sides of a moved visit.

For each matched visit, `moved` takes priority over `resized`, followed by `edited`. The fields list records all effective differences. Daybook compares the UTC start and elapsed duration, all-day dates and day count, source zone, status, transparency, summary, location and description. It omits unrecognized properties, alarms and other unsupported data. A change to the calendar name alone does not affect a visit.

`DTSTAMP` and `SEQUENCE` alone do not move or edit an appointment. The JSON counts increases and decreases in sequence across matched visits, including otherwise unchanged ones. Lower sequences warrant checking the file order and revision history. The supplied order always controls which file is treated as new.

## Measure occupied time

The report compares three independent unions of elapsed intervals clipped to the selected window.

| Effect | At each instant |
| --- | --- |
| `reserved` | At least one blocking visit |
| `simultaneous` | At least two blocking visits within that file |
| `against` | A blocking visit and at least one reservation in the reference calendars |

`gained` means that the condition holds only in the new version. `lost` means that it holds only in the old one. A triple booking counts once in the simultaneous intervals. A replacement that leaves the same interval reserved has no effect on that part of the time report. No pair identity is inferred. Use [conflicts](availability.md) to identify particular overlapping appointments.

Supply `--against FILE` up to 32 times with distinct local paths. Reference schedules can be event calendars or [free/busy snapshots](freebusy.md). Only their aggregate overlap appears. The reading-room revision adds one hour of conflict with the door desk and releases twenty minutes.

`--before MINUTES`, `--after MINUTES` and `--ignore-tentative` apply to all inputs. These controls affect only the time calculations. An appointment just outside the selected dates can affect the result through its buffer. Reservation-only inputs must cover that additional time.

## Output

```sh
mise run run -- changes 2026-03-27 2026-03-31 examples/reading-draft.ics examples/reading-final.ics --zone Europe/Stockholm --json
mise run run -- changes 2026-03-27 2026-03-31 examples/reading-draft.ics examples/reading-final.ics --zone Europe/Stockholm --times-only --ignore-tentative --csv
```

- Text shows time changes and a line for each version of a changed visit. JSON includes both full [agenda entries](ical.md), their sequence numbers and the field differences. CSV has one row per changed occurrence with both UTC ranges, titles, locations, status and sequence. Treat imported CSV values as data.
- `--times-only` omits event identities, details, calendar names and revision counts. JSON still includes the window, busy policy and changed intervals. CSV switches to one row per gained or lost range. This mode is required if either revision is a free/busy file. The result still discloses actual changes to the schedule.
- The detailed report accepts up to 5,000 changed visits and 4 MiB of selected event text. Each effect admits 20,000 changed ranges. Narrow the date range if these limits or the [calendar input limits](ical.md) are exceeded.
