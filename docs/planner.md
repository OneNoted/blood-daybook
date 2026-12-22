# Offline meeting planner

Run these commands from the project root. Opening a finished planner requires only a current browser with JavaScript enabled.

```sh
mise run demo
mise run run -- planner 2026-03-02 2026-03-09 examples/workshop.team --durations 30,60 --step 10 --json
```

Open `build/daybook.html`. The demo command replaces it and the [visual agenda](visual-agenda.md) example each time. The schedule belongs to a fictional printing cooperative. It combines split shifts, a work calendar, appointment buffers, a room and guest preferences across the March clock changes.

## Plan a handover

1. The first suggestion is Monday, March 2, at 15:00 in Stockholm. All four people prefer this time. The room is available.
2. Switch **View in** to New York. The same 45-minute meeting now starts at 09:00. The right panel shows each participant’s own clock. Each row in the chart uses the display clock.
3. Switch back to Stockholm and pick Tuesday, March 3. Choose 17:30. The bindery is off shift before the end of the meeting. Choose **All 4** to remove starts that exclude either optional guest.
4. Choose March 8 in New York. There are 23 elapsed hours and no starts. Try the suggested next date or use **Find best time** to return to the highest-ranked start with the current filters.
5. Use **Copy** for a text description of the time in the selected clock and UTC. If the browser restricts clipboard access, select the text in the dialog. **Save hold** downloads one tentative iCalendar appointment with a fresh identifier and the current UTC creation time. The title is `Meeting hold`. No attendees, team labels, reminders or source event details are included.

The date strip summarizes the continuous openings for required people and resources. The stronger color marks time shared with all optional participants. The number underneath counts possible starts for the current duration and attendance filter. A narrow opening can have no valid starts. The star among the time choices identifies the best start on the selected date. Meeting rank in the detail panel covers the entire snapshot.

Click a schedule near the time you want or select the exact time beneath it. Left and right arrow keys move one date. Use `[` and `]` to move by one available start. Press `?` for the guide. The browser address fragment records clock, date, filters and selected instant when permitted. It does not contain the snapshot itself. **Print** uses the current date and meeting.

## Build a file

```sh
mise run run -- planner 2026-11-01 2026-11-02 examples/overnight.team --durations 60,30 --step 30 --html overnight.html
```

The two readings of 01:30 in New York have different UTC offsets. Pick the first one with a 60-minute duration. The meeting ends at the second 01:30, exactly one elapsed hour later.

- Use a [team file](teams.md) and 1 through 42 dates with an exclusive end. The team clock determines the range and the grid. `--zone ZONE` chooses another organizing clock when building the snapshot. Changing the display in the browser keeps that original grid.
- Choose one output. `--json` writes to standard output. `--html FILE` reads the local templates in `web/`, writes a file ending in `.html` and reports its size. The parent directory must exist. An existing destination needs `--replace`. Use separate paths for concurrent exports.
- The first duration opens by default. Choose up to eight distinct whole minutes from 1 through 1,440. Defaults are `45,30,60,90`. The default step is 15 minutes. `--step` accepts 1 through 1,440.
- A snapshot admits up to 12,000 ranked choices over all durations and up to 25,000 normalized intervals across shifts, free time, preferred time and shared windows. The [meeting search limits](teams.md) also apply to each duration. Use fewer dates, fewer durations or a larger step for dense calendars.

## Data boundary

Both formats contain team and member names, member identifiers and roles, clock names and offsets, the date range, working hours, available and preferred intervals, shared windows and ranked options. Times in JSON are integer Unix seconds. Intervals include the start and exclude the end. Clock sections extend through the last possible end instant so a meeting ending on a transition can show the new offset.

Recipients can infer reservations by comparing available intervals with working hours and can inspect all dates and options regardless of the visible filters. Treat a planner like a schedule. Before sending it, review the team labels and the date range. For a smaller disclosure use a [free/busy file](freebusy.md). A snapshot never refreshes itself. Regenerate it when the calendars or clock rules change.

`mise run verify` includes the independent Python checks. `mise run test-demo` additionally requires recent Node.js and Chromium. It rebuilds the example and exercises the display model, six window widths, keyboard controls, clock changes, empty results, printing, clipboard fallback and importing downloaded holds.
