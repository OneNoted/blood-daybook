# Clocks supplied by a calendar

A `VTIMEZONE` gives the local clock rules used by events in one calendar. When it names a system zone, the embedded definition wins within that file. A second file with the same name can use its own rules or the system’s rules. Display zones, team profiles, floating events and whole-day dates still use the selected system clock. A timestamp ending in `Z` always means UTC.

```sh
daybook check examples/bay.ics --json
daybook transitions Bay/Hill 2026 --calendar examples/bay.ics
daybook convert 2026-10-25T02:15 Bay/Hill UTC --fold both --calendar examples/bay.ics
daybook agenda 2026-03-26 2026-04-02 examples/bay.ics
```

`Bay/Hill` is a fictional clock. It advances from UTC+05:30 to +06:00 at 02:00 on the last Sunday of March. In October it returns at 02:30, repeating 30 minutes. At 02:15 on October 25, 2026, the two readings correspond to 20:15 and 20:45 UTC on October 24. A recurring check at 02:15 skips the missing spring time without consuming one of its three visits.

`convert`, `at` and `transitions` accept one `--calendar FILE`. They read clock definitions from a calendar and can still use other installed zones in the same query. Supply at least one definition. Use `check` to validate the event content too. JSON `embedded_zones` lists the names with file-local definitions. The former `system_zone_overrides` field was removed when the lookup policy changed.

## Historical and ongoing rules

Daybook reads the clock subset of [RFC 5545 section 3.6.5](https://www.rfc-editor.org/rfc/rfc5545.html#section-3.6.5). A definition needs a distinct nonblank `TZID` and one through 128 `STANDARD` or `DAYLIGHT` observances. Each must include these fields.

- `DTSTART` gives a local date-time, without a zone name or UTC suffix.
- `TZOFFSETFROM` gives the offset in which `DTSTART` and the rule are written.
- `TZOFFSETTO` gives the resulting offset. Both offsets use signed hours and minutes, with optional seconds. Negative zero is invalid.

The first `TZNAME` supplies the label. An omitted name gets a numeric label. Explicit `RDATE` lists also use the prior local clock. A yearly rule may be bounded by `COUNT` or by an inclusive `UNTIL`. The first date does not have to match the rule, since Outlook writes clocks that start in 1601 on a date of their own. Transition instants use the prior offset. Duplicated identical onsets collapse. Two different offsets that start at the same instant fail import. Apple Calendar writes only the rules in use today, so the offset before a change can differ from its `TZOFFSETFROM`. The last change before an instant decides its offset.

Before the first onset the reader uses the first declared prior offset. After a finite history the last resulting clock stays in effect. A rule without an end has to repeat every year. Beyond that it can use the parts that a [yearly rule for events](recurrence.md) can.

Daybook does not retrieve `TZURL` links, update the system database or copy zone definitions into normalized UTC snapshots. Unsupported embedded rules fail explicitly. Use an authoritative UTC snapshot when a more complex clock definition is needed.
