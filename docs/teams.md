# Meeting planning

A team file records people and shared resources with their local schedules. The example uses only fictional work. Read the file before loading it. A team can reference other local calendar and work files.

```sh
mise run run -- roster examples/press.team
mise run run -- together 2026-03-09 2026-03-14 examples/press.team --everyone --min 45
mise run run -- suggest 2026-03-09 2026-03-14 examples/press.team --duration 45 --limit 3 --distinct-days
```

`roster` validates the team and its referenced files. It lists clocks, date overrides and the coverage of any reservation snapshots. `together` computes maximal shared windows. `suggest` ranks individual starts of a fixed elapsed length. They work locally and do not send invitations. See [weekly meetings and tentative holds](weekly.md) to compare a run of dates or save a selected time.

For one visit per guest, use [separate appointments](appointments.md). When no meeting fits, [diagnose the barriers](diagnostics.md) to compare the closest starts or check a specific clock reading. Use a [flexible rotation](rotation.md) to move the meeting each week and distribute less convenient times across the team. Build an [offline planner](planner.md) to compare starts on a chart, adjust attendance or download a tentative hold in the browser.

## Team format

The first directive is `team ZONE NAME`. Every `member ID ROLE ZONE LABEL` starts a new entry. Names and labels take the rest of the line. Identifiers start with a lowercase ASCII letter and allow up to 48 lowercase letters, digits, hyphens or underscores. The roles are `required`, `optional` and `resource`. A resource must be available but does not count as a person. At least one person is required.

```text
team Europe/Stockholm Friday review

member desk required Europe/Stockholm Studio
hours MO,TU,WE,TH 09:00-12:00,13:00-18:00
hours FR 09:00-16:00
prefer MO,TU,WE,TH,FR 14:00-16:00
date 2026-03-13 closed
calendar press.ics
buffer 10 5

member courier optional America/New_York Morning courier
hours MO,TU,WE,TH,FR 08:00-15:00
calendar shift.ics
tentative ignore

member room resource Europe/Stockholm Meeting room
work 09:00-18:00 press.work
```

- A member needs weekly `hours` or `work HOURS FILE`. Each weekday may be assigned once. `work` uses a [working calendar](calendar.md) with the given hours on every open day. Place it before date overrides.
- `busy WEEKDAYS HOURS` takes the same hours out of every week, such as `busy TU,TH 12:00-13:00` for lunch. It works like a repeating event in a calendar file, so the buffers apply to it. Each weekday may appear once, with several ranges separated by commas.
- `date DATE closed` replaces that day’s shifts with none. `date DATE HOURS` supplies replacements. Each override is unique, including decisions in a work file. Split and overnight shifts use the [opening-hour rules](availability.md).
- `prefer WEEKDAYS HOURS` is optional. Without it, every available moment counts as preferred. With it, only the specified weekly periods qualify, even on dates with changed shifts. A preference never opens a closed shift.
- A member can have zero or more `calendar FILE` lines. Relative paths resolve beside the team file. The rest of the line is the path, including any spaces. Floating and all-day events follow the member’s clock. [Free/busy coverage](freebusy.md) must include the search and any extra time needed for buffers.
- `buffer BEFORE AFTER` adds the given minutes around reservations. `tentative block` is the default. `tentative ignore` omits tentative holds.

The team supports up to 32 entries including resources and 64 calendar references, with a maximum of 32 per entry. A team search spans up to 366 dates. Use the team clock for date boundaries and the grid or choose `--zone ZONE`. Individual shifts and events still use the member clocks.

## Windows and ranked starts

`together` uses the required people and all resources. `--everyone` adds every optional guest. `--min MINUTES` drops shorter windows. The JSON includes full totals before filtering, the time left in qualifying windows and aggregate counts per member. The CSV lists just the windows.

For `suggest` choose `--duration MINUTES` from 1 to 1,440. Starts fall on a 15-minute grid by default. `--step MINUTES` accepts 1 through 1,440. The grid restarts at local midnight and includes both readings of repeated times. Meeting duration is elapsed, so a meeting may cross a clock change. A participant must be available continuously to attend.

Use `--days MO,WE` to reserve only Monday and Wednesday, or `--hours 09:00-11:00,14:00-17:00` to limit the time within each day. These restrictions apply to appointments and recurring meetings. They use the organizer’s clock, including any `--zone` override. The entire meeting must fit the permitted hours. An overnight shift starts on the selected weekday and can extend into the next date. For example, `--days SA --hours 23:00-02:00` permits a Sunday start at 01:00, even when the search starts on Sunday.

By default every required person and resource must be free. `--quorum PEOPLE` can raise attendance up to the number of people. `--everyone` requires that maximum. Choose one option.

Eligible starts sort by these criteria in order.

1. More attending people.
2. Fewer seconds outside preferred hours for the most inconvenienced attendee.
3. Fewer such seconds summed over attendees.
4. Earlier UTC start.

The first five non-overlapping choices appear by default. Change the count with `--limit 1` through `--limit 100`. `--overlap` allows alternative starts that overlap higher-ranked meetings. `--distinct-days` keeps at most one start per date in the organizer’s clock. These are greedy alternatives, without any guarantee of packing the most meetings into the week. The search stops above 50,000 candidate starts or 500,000 member evaluations.

`--json` includes counts before diversity filtering, each participant’s local endpoints and an attendance status. `--csv` gives one row per choice and member. They expose names, availability and preferences. Neither includes private booking text.
