# Scores, schedules and standings

[Roadmap](../../ROADMAP.md) · MLB and NFL · live game verification pending

Show up to three games for a single favorite or one per team for multiple favorites.

## Approach

Configure league and stable team IDs. Prefer a documented league feed behind a replaceable adapter. Normalize game ID, teams, scores, start instant, status and update time. Deduplicate a matchup between two favorites.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [x] Replay a scheduled game, live score, extra innings, postponement and final. Distinguish zero scores from missing values.
- [x] Verify local kickoff across midnight and retain announced results on timeout.
- [x] Check that two favorites in one game trigger only one request and one card.
- [x] Simulate simultaneous games, faster polling, stale data and final results on the [Live Now slide](../../README.md#live-now).

## Providers and configuration

The [MLB adapter](../../README.md#mlb-scoreboard) polls every five minutes by default and honors Retry-After. The [NFL adapter](../../README.md#nfl-scoreboard) defaults to unofficial ESPN schedules without credentials. Authenticated testing of the optional BALLDONTLIE adapter remains open.

[Standings](../../README.md#standings) work independently of scoreboards. Configure multiple leagues, conferences, MLB subleagues or divisions in display order. Each group gets one slide by default, showing up to eight teams. Set `show_all: true` globally or per group to add pages of eight.

## Pi 3 acceptance

- [x] At `e760041`, retrieve and render three matchups per league off-screen.
- [x] At `36c5044`, verify off-screen that Live Now stayed hidden when neither feed reported a game in progress.
- [x] At `c6955c3`, validate 32 NFL and 30 MLB rankings off-screen, including four pages for the full MLB table.
- [x] At `c6955c3`, verify the physical display showed four NFC North teams followed 15 seconds later by the top eight NFC teams.
- [ ] During a real game, check that Live Now appears, scores update and the slide disappears after the last game ends.
- [ ] Verify offline fallback and recovery on the Pi using the [testing guide](../testing.md).
