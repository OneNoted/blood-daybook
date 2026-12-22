# Daybook

A calendar and availability planner in Blood. Read actual time zone data, expand recurring series, compare schedules and share a local calendar file.

## Build

Install [mise](https://mise.jdx.dev/) and review [mise.toml](mise.toml). Mise builds the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter once and shares it between projects.

```sh
mise trust
mise install
mise run test
mise run run -- --help
```

## Check a date

```sh
mise run run -- date 2021-01-01 --json
mise run run -- date 2024-03-01 --add -1
```

The first day of 2021 belonged to ISO week 53 of 2020. Subtracting a day from the first of March in 2024 yields Thursday, February 29. The calculator uses the proleptic Gregorian calendar from 0001 through 9999. Unix day zero is 1970-01-01.
