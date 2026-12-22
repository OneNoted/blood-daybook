# Dates and working calendars

```sh
mise run run -- date 2020-W53-5
mise run run -- date 2024-060 --add 7 --json
mise run run -- week 2020-W53
mise run run -- month 2026-03 --work examples/press.work
mise run run -- year 2026 --work examples/press.work --json
mise run run -- span 2026-03-01 2026-04-01 --work examples/press.work
mise run run -- move 2026-03-05 1 --work examples/press.work
```

Daybook uses the proleptic Gregorian calendar for the years 0001 through 9999. The rules apply even before individual regions adopted them. Unix day zero is Thursday, 1970-01-01. The calendar calculations do not use the computer’s current time or local time zone.

## Date inputs

| Form | Example | Meaning |
| --- | --- | --- |
| `YYYY-MM-DD` | `2021-01-01` | First day of January |
| `YYYY-DDD` | `2021-001` | First day of the year |
| `YYYY-Www-D` | `2020-W53-5` | Friday in ISO week 53 of 2020 |

All three inputs above identify the same date. Use any of these spellings with `date`, `span` and `move`. The year, month and day must have the shown number of digits. Day 366 requires a leap year. ISO week one includes January 4. Each week belongs to the year of its Thursday, and Monday is weekday one. Use `week YYYY-Www` for a full week. The last two days of 9999-W52 are beyond the supported range, so that view has five dates and its JSON flag `clipped` is true.

## Openings and closures

By default working days are Monday through Friday. Supply a UTF-8 work calendar for a different week or to declare exceptions. The [print shop](../examples/press.work) closes on a Friday and opens on the following Saturday.

```text
week MO TU WE TH FR
closed 2026-03-06 Ink delivery
open 2026-03-07 Open studio
```

The first nonblank line lists open weekdays. Use one or more distinct codes from `MO TU WE TH FR SA SU`. Each following line is `open` or `closed`, a calendar date in `YYYY-MM-DD` form and an optional label. A date may appear once. Its explicit decision wins even on weekends. The input limit is 128 KiB with up to 4,096 exceptions and 200 bytes per label. No country-specific holidays are assumed.

`month` prints the ISO week next to each Monday-first row. A dot marks a normal day off. Plus and minus mark explicit openings and closures. JSON supplies null cells outside the month and gives each date its status and label. `year` adds working days and days off by month and for the complete year.

## Deadlines and spans

`span START END` includes the start and excludes the end. Equal dates give an empty span. Reversed dates are rejected. Whole weeks contribute a constant count. The remaining days and exceptions inside the range supply the correction.

`move DATE N` counts N open dates strictly after the start. Use a negative N to go backward, again skipping the start. Zero leaves the date unchanged, even if it is closed. For ordinary calendar-day movement use `date DATE --add N`. The deadline search doubles a candidate distance until it contains enough openings, then finds the shortest sufficient distance by binary search.

All commands support `--json`. Invalid dates and malformed arguments write a diagnostic to standard error and return status 2. File diagnostics give the file and source line where available.
