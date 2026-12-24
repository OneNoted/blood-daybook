# Repeating appointments

```sh
daybook check examples/bindery.ics
daybook agenda 2026-03-07 2026-03-11 examples/bindery.ics --zone America/New_York
daybook agenda 2026-03-01 2026-04-03 examples/edits.ics --zone Europe/Stockholm --json
```

The overnight humidity check runs three times. March 8 has no 02:30 in New York, so the dates are March 7, 9 and 10. The bindery equipment check uses the last weekday in each month. The clinic moves one Wednesday in March to a Thursday in April.

## Selecting dates

A supported master has a single `DTSTART`, at most one `RRULE`, and any number of `RDATE` and `EXDATE` lists. `check` counts master events, distinct listed additions and exclusions, and detached changes. It validates the rule and start without generating an unbounded series.

| Part | Interpretation |
| --- | --- |
| `FREQ` | `SECONDLY`, `MINUTELY`, `HOURLY`, `DAILY`, `WEEKLY`, `MONTHLY` or `YEARLY` |
| `INTERVAL` | Positive stride over complete periods, default 1 |
| `WKST` | First day of a week, default `MO` |
| `BYMONTH` | Calendar months 1 to 12 |
| `BYWEEKNO` | Weeks 1 through 53 or −1 through −53. Yearly only |
| `BYMONTHDAY` | Days 1 to 31 or −1 to −31 from the end. Unavailable for weekly rules |
| `BYYEARDAY` | Ordinals 1 to 366 or −1 to −366. Yearly or subdaily |
| `BYDAY` | Weekdays `MO` through `SU`. Signed ordinals such as `2TU` or `-1FR` for monthly and yearly rules |
| `BYHOUR` | Local hours 0 through 23 |
| `BYMINUTE`, `BYSECOND` | Minutes and seconds 0 through 59 |
| `BYSETPOS` | One-based positions in each period’s selected starts, with negative values counted from the end. Requires another BY part |
| `COUNT` | Number of generated starts including the anchor |
| `UNTIL` | Inclusive last permitted start: a UTC time, a local time on the clock of the series, or a date, which includes that whole day |

Omit both limits for an open series. Do not combine them. An ordinal weekday on a yearly rule refers to the whole year unless `BYMONTH` specifies months. Then each selected month has its own ordinal weekdays. `BYSETPOS` applies across the entire frequency period. For example, `FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1` chooses one final weekday each month, without accounting for holidays.

The first period is considered in full before dropping earlier dates. The [iCalendar recurrence specification](https://www.rfc-editor.org/rfc/rfc5545.html#section-3.8.5.3) does not say what happens when the rule does not select its own `DTSTART`. Daybook then takes `DTSTART` as the first start, counts it toward `COUNT`, and goes on with the rule, as the common calendar programs do. `check` lists such a start among the explicit dates. Invalid calendar dates and generated wall times in clock gaps are skipped before counting. A positive duration in days and an exact elapsed duration can differ across a clock transition. See [calendar file semantics](ical.md).

## Numbered weeks

```sh
daybook agenda 2026-12-23 2027-01-09 examples/inventory.ics --zone Europe/Stockholm
```

A yearly rule with `BYWEEKNO` uses complete week years. The first week starts on `WKST` and contains January 4. For a Monday start this gives ISO weeks. A selected week can include dates from two calendar years. Daybook anchors the interval to the week year of `DTSTART` and applies set positions across the whole week year. Month, day-of-month and day-of-year filters inspect each actual civil date. A bare week number selects every day of that week. Use `BYDAY=MO` for Mondays alone. Numeric weekdays such as `1MO` are invalid with numbered weeks.

Week −1 is the last week even when there are only 52 weeks. Selecting both `53` and `-1` in a 53-week year still gives one final week. Week 53 by itself selects nothing in a shorter year. The [capacity report](capacity.md) uses the same week boundaries and accepts a custom first weekday.

## Repeating within a day

```sh
daybook agenda 2026-03-29 2026-03-30 examples/stewards.ics --zone Europe/Stockholm --find floor
daybook agenda 2026-03-28 2026-03-29 examples/stewards.ics --zone Europe/Stockholm --find lamps
```

The first command shows six floor walks across a clock change, including the walk moved to 03:20. The second shows five short lamp checks seven minutes apart. The grid stays aligned to the starting local clock even if the stride does not divide an hour or a day. Missing local times are skipped. A repeated hour uses the earlier reading. Use UTC starts for a uniform elapsed cadence.

For timed events, clock selectors finer than the frequency generate the listed values. Coarser or equal fields filter periods. Omitted finer fields take their values from `DTSTART`. For example, `FREQ=HOURLY;BYHOUR=10,14;BYMINUTE=15,45` limits the eligible hours and then creates starts at minutes 15 and 45 of each. With a daily frequency all four combinations fall into the same period. Adding `BYSETPOS=-1` then selects only 14:45 each day.

A rule anchored at minute 45 may also select minute 15. The first minute 15 is earlier than the anchor and contributes nothing to the count. Invalid generated times disappear before the positions are evaluated. An explicitly supplied start in a gap follows the [calendar reader’s offset policy](ical.md). For named clocks an explicit shifted start and a generated visit at that same instant count once.

## Editing one instance

- `RDATE` contributes starts independently of the rule limit. A `VALUE=PERIOD` can supply an end or a positive duration for a timed start. It takes precedence over the master length. Conflicting explicit lengths are rejected.
- Duplicate starts collapse. `EXDATE` removes generated or added starts without changing what counts toward `COUNT`.
- Another `VEVENT` with the same UID and a `RECURRENCE-ID` replaces that original start. Its position in the file is immaterial. A cancellation may omit `DTSTART` when it also omits end and duration. A key that names no occurrence, or no series in the file, adds an appointment. An exclusion and a detached change for the same key suppress the original once and keep the replacement.
- Missing summary, location, description, transparency, status, sequence or length inherit from the master. An explicit period can supply the inherited length. An empty text field clears it. A cancelled master suppresses its entire series.
- All-day and floating values must stay within their respective domains. UTC and named clocks match by instant. An unzoned floating value cannot silently replace a zoned event.

JSON and CSV carry the original UID plus `recurrence_id`. This key is a compact date, floating local timestamp or UTC timestamp. It is empty for a standalone event. A moved occurrence keeps its original key even if a different query now finds it. Export writes one standalone event per result and appends `/` and the key to each series UID. No future rule survives the snapshot.

## Boundaries

`EXRULE` and `RANGE=THISANDFUTURE` are unsupported. The reader rejects subdaily frequencies and clock selectors for whole-day events. The rules inside an [embedded clock](embedded.md) follow the same table. There is no leap second support. Each period may produce up to 250,000 clock candidates before applying gap and position filters. No interpolation of multiple revisions. Use a single snapshot per calendar. The reader limits work in both validation and expansion. Open rules seek to a period near the requested dates. Counted rules can require scanning from the start to account for gaps and skipped dates. Prefer `UNTIL` when querying long-lived series with complex filters. The agenda stops on excess work instead of returning a partial schedule.
