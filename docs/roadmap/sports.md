# Favorite-team scores and schedules

[Roadmap](../../ROADMAP.md) · MLB and NFL implementation · Pi acceptance pending

Show up to three games for a single favorite or one per team for multiple favorites.

## Approach

Configure league and stable team IDs. Prefer a documented league feed behind a replaceable adapter. Normalize game ID, teams, scores, start instant, status and update time. Deduplicate a matchup between two favorites.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [x] Replay a scheduled game, live score, extra innings, postponement and final. Distinguish zero scores from missing values.
- [x] Verify local kickoff across midnight and retain announced results on timeout.
- [x] Check that two favorites in one game trigger only one request and one card.

The Linux development host passed 57 tests and a twelve-slide simulated rotation. The Pi retrieved and rendered three Brewers games and three Packers games off-screen. Hardware display and in-progress game verification remain pending. See the [testing guide](../testing.md).

## Decision

MLB is first. The optional adapter uses a configurable five-minute default and honors Retry-After. See the [setup and data terms](../../README.md#mlb-scoreboard). No published quota is assumed.

## NFL follow-up

The default NFL adapter reads the unofficial ESPN team schedule without credentials. The BALLDONTLIE Games adapter remains available as a keyed alternative. The synthetic fixture includes an in-progress game, a kickoff crossing UTC midnight and an overtime final. Check the [setup instructions](../../README.md#nfl-scoreboard) before authenticated testing. Confirm the live status display, provider timing and offline fallback on the Pi.

## Live games

The [shared live slide](../../README.md#live-now) follows the scoreboards. Synthetic tests cover activation, simultaneous games, stale data, final results and the faster polling interval. An actual in-progress game still needs physical verification.
