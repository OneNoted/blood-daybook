# Weekly meetings and tentative holds

`weekly` searches for a weekday and time that stay fixed on the organizer’s clock. It uses the same [team file](teams.md), attendee rules, resources and preferences as `suggest`. The date range must consist of 2 through 26 complete seven-day blocks. Any weekday can start the range. Dates use the team zone unless `--zone ZONE` overrides it.

```sh
mise run run -- weekly 2026-03-02 2026-04-06 examples/edition.team --duration 45 --limit 1
mise run run -- weekly 2026-03-02 2026-04-06 examples/edition.team --duration 45 --limit 1 --max-missed 1
```

The first search returns no repeating time. The studio closes for one of the five Mondays. In the second search, four visits fit at 15:00 in Stockholm. The courier attends at 09:00 in New York before the American switch, 10:00 during the gap between the American and European switches, then 09:00 again at the end of March.

## Ranking a run

The default requires every date. `--max-missed N` can permit absences as long as two or more meetings remain. The first date can be missed. Each actual visit must fit wholly inside the planning window and all required shifts. A quorum applies independently on each date. Different optional people can satisfy it. Use `--everyone` to require the same entire group.

Weekly alternatives sort by the following priorities, in order.

1. More actual meetings.
2. More people at the least attended visit.
3. Greater total attendance across the run.
4. Smaller maximum time outside preferred hours accumulated by any person.
5. Smaller total time outside preferred hours summed over all attendees.
6. Earlier local time in the first seven days of the search.

Resource availability is mandatory and carries no preference score. A person’s missed visits contribute no preference cost. Most search options match `suggest`. The maximum `--limit` is 20. The default keeps five non-overlapping alternatives. `--overlap` permits competing visits at intersecting instants. `--distinct-days` restricts the result to one alternative per weekday.

## Interpreting missed dates

A nonexistent local clock is a missed `clock-gap` date. At a repeated time the first occurrence is used. A visit beyond the query boundaries is `outside-window`. An unavailable required person or resource yields `required`. Too few available guests yields `quorum`. JSON lists the intended organizer-local time and any unavailable member IDs. A scheduled visit also includes each member’s own clock. CSV provides one row per alternative and week. Missed dates have empty UTC fields.

## Saving a hold

Both `suggest` and `weekly` can write a tentative calendar event. Use the same search options as the displayed alternatives, with the one-based rank. Another run reads current files, so confirm the resulting times when those files may have changed.

```sh
mise run run -- weekly 2026-03-02 2026-04-06 examples/edition.team --duration 45 --max-missed 1 --hold 1 --uid edition-review-03 --stamp 2026-02-20T08:30Z --title "Edition review" > review.ics
mise run run -- agenda 2026-03-02 2026-04-06 review.ics --zone America/New_York
```

Provide a separate public identifier, UTC stamp and title. An optional `--location` supplies a place. A single `VEVENT` uses `STATUS:TENTATIVE`, a UTC start and the requested elapsed duration. Later visits use explicit UTC `RDATE` entries. A missed visit stays absent. No additional weeks are generated. The output excludes participant identities, e-mail addresses, files, reasons and calendar contents. It does contain the chosen times and supplied text. Daybook writes only to standard output and never sends an invitation, books a space or updates the source files. Redirect to a new path.
