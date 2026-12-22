# Local times and instants

For time zones supplied by an iCalendar file, see [embedded calendar clocks](embedded.md).

A wall reading can name one instant, two instants or no instant. Daybook requires a decision for an ambiguous or missing time in the conversion command. A Unix second already identifies an instant.

```sh
mise run run -- convert 2024-11-03T01:30 America/New_York Europe/Stockholm Asia/Kathmandu --fold both
mise run run -- convert 2024-10-06T02:12:34 Australia/Lord_Howe UTC --gap forward --json
mise run run -- at -1 UTC America/New_York Asia/Tokyo
mise run run -- transitions Pacific/Apia 2011
mise run run -- transitions Australia/Lord_Howe 2050 --json
```

## Convert a reading

Write `YYYY-MM-DDTHH:MM` or `YYYY-MM-DDTHH:MM:SS`. Supply the original zone first, then any additional zones. The result always includes UTC and signed Unix seconds. A second occurrence during a fold has a different offset and a different Unix time even though the local label matches. A nonzero `shifted_seconds` in JSON means a requested time fell in a gap.

| Choice | Effect |
| --- | --- |
| `--fold earlier` | First chronological occurrence |
| `--fold later` | Last chronological occurrence |
| `--fold both` | All occurrences in chronological order |
| `--gap forward` | Add the full missing interval to the reading |
| `--gap backward` | Subtract the full missing interval from the reading |

The gap policy preserves your position inside the gap. If a clock skips 02:00 through 02:29:59, a reading of 02:12:34 shifts to 02:42:34 or 01:42:34. The same rule handles whole missing dates. Without a policy the command returns status 2 for an affected local time.

`at` accepts whole seconds since 1970-01-01T00:00:00Z, including negative values. Both commands accept up to 128 distinct zone names. Local and UTC date labels must remain within 0001 through 9999.

## Inspect a transition

`transitions ZONE YYYY` lists transitions whose **UTC instant** falls inside that year. The local date can be in a different year. A row pairs the last second before the transition with the first second afterward. `delta_seconds` is the change in offset. A positive change opens a gap. A negative change makes a fold. A label change does not move the clock.

## Data and limits

The named-zone reader uses [TZif](https://www.rfc-editor.org/rfc/rfc9636.html) files from `/usr/share/zoneinfo`. Use the same zone data on two computers for reproducible results. UTC is built in. Local clock names are case-sensitive. Names are relative to that directory. The host's local time zone, TZ environment setting and internet services are never consulted.

The parser accepts versions 1 to 4, selects the wide block where present, and checks the lengths and references before reading each table. It supports offsets from −89,999 through 93,599 seconds. The table must fit in 1 MiB with at most 65,536 transition records. An unspecified clock marked `-00` produces a diagnostic. When transitions exist without a continuation, Daybook declines to project beyond the last transition. Leap-second tables and a seconds field of 60 are unsupported.

After the table, [recurring zone rules](https://man7.org/linux/man-pages/man3/tzset.3.html) can describe a fixed clock or an explicit pair of seasonal changes. Future projections use the installed rules. Historical and future answers can change when zone data is updated.

`mise run verify` compares selected time zones, changes and local inversions with Python's `zoneinfo`. Run `mise exec -- python3 tests/zones.py --all` to test each installed named zone at historical and future instants, including diagnostics for unspecified clocks.
