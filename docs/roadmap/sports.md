# Favorite-team scores and schedules

[Roadmap](../../ROADMAP.md) · MLB and NFL implementation · Pi acceptance pending

Show one game per favorite team with opponent, start time or score and game status.

## Approach

Configure league and stable team IDs. Prefer a documented league feed behind a replaceable adapter. Normalize game ID, teams, scores, start instant, status and update time. Deduplicate a matchup between two favorites.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [x] Replay a scheduled game, live score, extra innings, postponement and final. Distinguish zero scores from missing values.
- [x] Verify local kickoff across midnight and retain announced results on timeout.
- [x] Check that two favorites in one game trigger only one request and one card.

On the sports implementation based on 153160f, the Linux development host passed 21 tests and an eight-slide in-memory rotation. Synthetic fixtures covered the checks above. A historical MLB response for July 4–6, 2025 also produced two cards for three favorites. See the [testing guide](../testing.md). A live in-progress game and physical Pi remain untested.

## Decision

MLB is first. The optional adapter uses a configurable five-minute default and honors Retry-After. See the [setup and data terms](../../README.md#mlb-scoreboard). No published quota is assumed.

## NFL follow-up

The NFL adapter uses the documented BALLDONTLIE Games endpoint with a separate switch and credentials. The synthetic fixture includes an in-progress game, a kickoff crossing UTC midnight and an overtime final. Check the [setup instructions](../../README.md#nfl-scoreboard) before authenticated testing. Confirm the live status display, provider timing and offline fallback on the Pi.
