# Why a meeting does not fit

The `why` command answers two questions. Can a specific time work, and if no time works, which people or resources would have to become available? It only reports. It cannot change hours, release reservations or send invitations.

## Inspect a proposal

```sh
mise run run -- why 2026-03-02 2026-03-03 examples/workshop.team --at 14:30 --duration 60 --everyone
mise run run -- why 2026-03-03 2026-03-04 examples/workshop.team --at 17:30 --duration 45 --everyone --json
```

On Monday, Dispatch is reserved from 08:30 to 08:45 in New York, the first fifteen minutes of the proposed meeting. The report includes the handover buffer. On Tuesday the bindery closes at 17:45 in Stockholm, half an hour before the proposed end. Only a meeting that needs that optional guest has to account for the early closure.

`--at HH:MM[:SS]` checks the reading on every selected date in chronological order. `--days MO,TU` filters these by weekday. Use `--zone ZONE` to choose the reference clock. The default comes from the [team file](teams.md). Omit `--step` and `--hours` for an exact time. A local reading that does not exist is listed under `clock_gaps`. A meeting extending beyond the end of the range appears in `outside_window`. A repeated time may produce two results, with distinct UTC offsets.

```sh
mise run run -- why 2026-03-08 2026-03-09 examples/overnight.team --at 02:30 --duration 30
mise run run -- why 2026-11-01 2026-11-02 examples/overnight.team --at 01:30 --duration 30
```

## Compare the closest starts

```sh
mise run run -- why 2026-03-05 2026-03-06 examples/workshop.team --hours 14:00-18:00 --duration 45 --limit 2
```

None of the 14 starts works. At 17:15 Stockholm time one required person is unavailable for 20 minutes. At 15:30 another person has a 45-minute conflict. These are different conversations the organizer could have with the team. Neither start is bookable from this report.

Without `--at` the search evaluates every grid start that fits the organizer’s duration, hours and date range. If any starts fit, it shows only feasible results in [meeting rank order](teams.md), allowing overlap. If none fit, it compares distinct sets of barriers.

1. Each unavailable required person and resource is one affected entry. Calculate how many more optional guests are needed after restoring those required entries.
2. Select that many unavailable guests with the shortest missing times. Ties favor fewer off-shift seconds, then roster order.
3. Rank by fewer affected entries, lower total unavailable time, the shortest maximum missing time for any single entry, then fewer off-shift seconds. The usual meeting ranking for people currently able to attend settles ties.
4. Keep one best start per distinct set of affected member IDs. This gives representative alternatives. It does not enumerate every possible guest substitution.

The count of affected entries measures who would need to become available. One entry may have multiple reservations or closed periods. The time totals add seconds across people and resources. Overlapping periods belonging to different members both contribute. An interval outside working hours is always classified as off shift. Inside working hours, reservations include applicable buffers and tentative events according to the team’s policy.

## Read the counts

- `considered` counts intact meeting spans on the organizer’s grid or at the exact local time. No candidate may mean the grid and hours are incompatible before any member is checked.
- `feasible` counts starts satisfying the current quorum and every required person and resource. `required_blocked`, `resources_blocked` and `insufficient_guests` can overlap.
- Per-member `available`, `reserved` and `off_shift` are counts of starts. One proposal may involve both closed and reserved time. `sole_barrier` counts starts that would work if this entry alone became available. If just one additional guest is needed, multiple alternative guests can each receive credit.
- `--limit` controls the displayed results, default five and maximum twenty. Totals always use the full search. The normal [search limits](teams.md) apply, plus a cap of 2,000 detailed missing intervals.
- `--json` includes membership, interval details in member clocks, UTC endpoints and aggregate counts. `--csv` gives one row per displayed proposal. Empty and skipped wall times appear in text and JSON. Reports contain availability information but no appointment titles, source paths or reservation identifiers.
