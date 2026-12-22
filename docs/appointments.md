# Separate guest appointments

A [team file](teams.md) can describe a studio with several visitors. Every required person hosts every appointment. Every resource must also be available. Each optional person requests one visit. A visit belongs to just one guest, even when several guests could make that time.

```sh
mise run run -- appointments 2026-03-02 2026-03-03 examples/consult.team --duration 25 --turnaround 5
mise run run -- appointments 2026-03-02 2026-03-04 examples/consult.team --duration 25 --turnaround 5 --json
```

On Monday the print tutor and viewing table have six slots. Slipcase and Etching proofs share only the first one. Woodcut poster can attend only on Tuesday. Adding Tuesday makes room for all eight guests. The final plan keeps Monday’s first appointment for Slipcase. Etching proofs moves to Tuesday.

## The host timetable

Use an exclusive end date. Choose `--duration MINUTES` between 1 and 1,440. The local grid uses 15 minutes by default. Change it with `--step MINUTES`. `--turnaround MINUTES` accepts 0 through 1,440 elapsed minutes and defaults to zero. `--days`, `--hours` and `--zone` use the same [organizer controls](teams.md) as other meeting commands.

The timetable is fixed before guest preferences are considered. Start with the first grid point where the hosts and resources have a complete opening. After an appointment, advance by the requested turnaround and take the next complete opening on the grid. The gap separates appointments and can include a break or unrelated booking. Use member buffers to protect time around other bookings.

This rule keeps slot times stable when visitors are added or removed. It can leave gaps. If a meeting takes 20 minutes, turnaround takes 5 and the grid is 15 minutes, successive starts are at least 30 minutes apart. Changing the grid can produce a different timetable. Overnight shifts, folded hours and every clock conversion use elapsed instants.

## Assigning guests

The optimization considers every compatible pairing of a visitor and a fixed appointment. The objective, in order, is to maximize the number of placements, minimize total seconds spent outside the preferences of attending people, then minimize the sum of one-based slot positions. Equally good schedules may place different guests. No priority order is promised for tied guests.

The assignment uses a rectangular Hungarian algorithm. A private unassigned column per guest makes partial schedules possible. Three signed cost components preserve the objective order. For N guests only the best N options per guest need to enter the assignment graph. Even if every other visitor occupies one of those options, at least one remains free. Replacing a lower-ranked choice with that free option cannot worsen the result. The eligible count always refers to the full timetable.

Unplaced guests have one of two explanations.

- `no-opening` means no fixed slot fits the guest’s shifts and bookings.
- `capacity` identifies guests whose combined set of eligible slots is smaller than the group. Starting from the unplaced guest, Daybook follows each possible slot to its current occupant, then examines every option for those occupants. The report lists the resulting group and times. Giving one of those times to the unplaced visitor would leave someone else unplaced unless more room becomes available.

## Outputs and holds

JSON includes placements in chronological order, guest and staff clocks, opportunity counts, aggregate costs and shortage groups. CSV contains one row per guest, including unplaced guests. These reports reveal guest labels, schedules and preferences.

```sh
mise run run -- appointments 2026-03-02 2026-03-04 examples/consult.team --duration 25 --turnaround 5 --hold 1 --uid private-desk --stamp 2026-02-20T09:00Z --title Review > desk.ics
mise run run -- appointments 2026-03-02 2026-03-04 examples/consult.team --duration 25 --turnaround 5 --hold 1 --guest box --uid review-01 --stamp 2026-02-20T09:00Z --title Review > visit.ics
mise run run -- check visit.ics
```

`--hold 1` exports every scheduled appointment as a [tentative series](weekly.md), even when other guests remain unplaced. It omits turnaround gaps. Add `--guest ID` to export exactly that guest’s visit. Missing, unplaced and non-guest IDs fail. Give each calendar product a distinct public UID. The hold contains only your chosen metadata and the times. No guest names, attendee addresses or original calendar contents are added. No calendar is updated and no message is sent.
