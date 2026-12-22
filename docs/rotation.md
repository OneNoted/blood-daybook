# Flexible weekly meetings

Choose `weekly` for a fixed organizer weekday and time. Choose `rotate` when each week may have a different appointment. Both search the same [local team schedules](teams.md).

```sh
mise run run -- rotate 2026-02-23 2026-04-06 examples/rotation.team --duration 60
mise run run -- rotate 2026-03-02 2026-03-30 examples/workshop.team --duration 45 --step 10 --json
```

The translation example has two possible room reservations on Tuesdays, 13:00 and 16:00 UTC. On March 10 only the earlier time is free. On March 24 only the later time is free. Each appointment suits one required desk and one optional guest. The selected sequence starts early, late, early, late, late and early. Both required desks spend three hours outside their preferences. Each guest can attend three times.

The workshop example fills all 16 places across four meetings. It chooses Monday, Friday, Wednesday and Friday. The Wednesday meeting begins at 14:50 in Stockholm, ten minutes before the proof desk’s preferred time.

## Controls

Use a range of 2 through 26 complete seven-day weeks. Weeks begin on the first date you supply, in the organizing clock. Each visit must fit completely within a week. A week can be shorter or longer than 168 elapsed hours. Consecutive meetings can fall on adjacent dates across a week boundary. There is no minimum rest period between weeks.

- `--duration MINUTES` is required. `--step MINUTES` defaults to 15. Both accept 1 through 1,440. Starts follow the local midnight grid and both readings of repeated times qualify. Each visit uses its elapsed duration through any offset change.
- `--zone ZONE` overrides the team clock. `--days MO,WE` and `--hours 09:00-11:00,14:00-18:00` restrict the organizer’s permitted shifts. These flags also work in `suggest` and `weekly`.
- All required members and resources must be free. `--quorum N` raises the minimum number of people. `--everyone` requires all guests. Resources never count as people.
- `--max-missed N` allows up to N weeks with no eligible start. It defaults to zero. Leave space for at least two meetings. Every week with a feasible choice is scheduled if the limit permits the series.
- `--json` includes each week’s eligible count, highest attendance, selection, participant clocks and preference totals. `--csv` gives one row per week. An empty week is `unavailable`. When the missed-week budget fails, other weeks are `unselected` and no partial itinerary is emitted.
- `--hold 1` writes the chosen dates with the same [calendar metadata](weekly.md) required by other meeting commands. The search returns one complete schedule, so it does not accept `--limit`, `--distinct-days` or `--overlap`.

```sh
mise run run -- rotate 2026-03-02 2026-04-06 examples/edition.team --duration 45 --max-missed 1 --csv
mise run run -- rotate 2026-02-23 2026-04-06 examples/rotation.team --duration 60 --hold 1 --uid round-01 --stamp 2026-02-10T12:00Z --title "Translation meeting" > round.ics
mise run run -- agenda 2026-02-23 2026-04-06 round.ics
```

## How the sequence is chosen

The objective is lexicographic. An improvement higher in the list always takes priority. The search first maximizes attendance separately in each week. It then minimizes, in order,

1. The most meetings missed by any one person.
2. The largest total time any attendee spends outside their preferences.
3. The sum of that time across all attendees.
4. The sum of the running maximum missed count after each scheduled visit.
5. The sum of the running maximum time outside preferences after each scheduled visit.
6. The sequence of UTC starts, comparing the first difference.

The two running totals favor sharing inconvenience early when final outcomes tie. An absent guest accrues one missed visit and no preference cost. A week with no scheduled visit contributes neither.

Weeks are independent in feasibility. The search can therefore keep the highest attendance for each week, then group otherwise identical outcomes by their per-person costs. It keeps the earliest start in each group. When the same people can attend entirely inside preferred hours, costlier choices with exactly those attendees cannot win.

After each week a dynamic program keeps one history per vector of accumulated absences and preference seconds. Two histories with identical vectors have the same possible future costs. The better running totals and earlier start sequence settle that tie. A search exceeding 12,000 distinct histories in a week or 120,000 extensions overall returns a diagnostic. Narrow the shift windows, coarsen the grid or choose fewer weeks. The command never substitutes a partial or approximate optimum.
