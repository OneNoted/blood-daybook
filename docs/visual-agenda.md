# Offline agenda

Build a snapshot from local [calendar files](ical.md). Open the resulting HTML in a current browser with JavaScript enabled. It continues working after the files move or the internet disconnects.

```sh
daybook agenda 2026-03-01 2026-04-13 examples/spring-fair.ics examples/workshops.ics examples/reading-final.ics examples/reading-desk.ics --zone Europe/Stockholm --title "Spring print fair" --html fair.html
```

Open `fair.html`, or [the same page online](https://onenoted.github.io/blood-daybook/agenda/). To compare possible meeting times, write a [meeting planner](planner.md) instead.

## Visit the print fair

1. March 28 opens first. Seven entries occupy six hours. The long notice about the small press fair leaves time available. Four appointments overlap other appointments. The daily total counts each double-booked second once, resulting in 90 minutes.
2. Select **Conflicts** to keep those four visits in view. Hide **Door desk**. Two appointments remain visible. Faded bars still show the other commitments. The daily totals always include everything saved in the file.
3. Clear the filters and search for `gallery`. The tour starts at 11:30, at the replacement location. Expand the visit to see the full local endpoints, offsets, calendar name and elapsed duration. The event retains its original endpoints even if part of it falls outside the displayed dates.
4. Choose March 29. The overnight ink check begins at 01:45 and ends at 03:15. The offsets differ by an hour, so it only occupies 30 minutes. Use the list view for a full month of visits, then print the selected day. Printing expands the visible visits.

Arrows move by day or week. Page Up and Page Down move by month. Press `/` to search or `?` for help. **Next match** cycles through dates with matches across the entire snapshot. The result count counts each event once, including visits crossing midnight. The page initially chooses the date with the most time double booked, breaking ties by entry count and then earliest date. A fragment such as `#date=2026-03-29&view=list` opens a specific date and view. Filters are local to the current session.

## Make your own

```sh
daybook agenda 2026-03-27 2026-03-31 examples/reading-final.ics examples/reading-desk.ics --zone Europe/Stockholm --title "Reading room" --html reading.html
daybook agenda 2026-11-01 2026-11-02 examples/shift.ics --zone America/New_York --mask --html overnight.html
```

The second example contains an hour-long appointment that begins and ends at 01:30 on different UTC offsets. Every day uses elapsed seconds. The rows above the schedule fit the occupied intervals into the fewest lanes. Two reservations may share a lane when one ends as the next begins. An orange marker flags overlapping reservations. Points, transparent events and all-day notices marked transparent use no lanes. A date skipped by a clock change has no available time.

Choose an existing directory and a file ending in `.html`. An existing file needs `--replace`. Use separate paths for concurrent exports. The optional title is one line of up to 200 bytes. The end date is exclusive. A page covers 1 through 366 dates, at most 5,000 events, 20,000 daily entries and 2 MiB of calendar and event labels. The usual agenda input limits apply before filtering.

## Check what you share

CLI filters `--find` and `--busy` remove events before computing occupancy. Browser controls only change visibility. The page includes appointment titles, locations, calendar names, date and time information, source grouping, tentative status and occupancy. It omits filenames used as fallback labels, UIDs, descriptions, alarms and organizer data.

`--mask` replaces source names and appointment titles with generic labels and removes locations. Exact times, counts, source grouping, tentative status, occupancy and your chosen page title remain visible. A [free/busy file](freebusy.md) can disclose less. To refresh a snapshot, rebuild it with the updated files and zone rules.
