# Favorite-team scores and schedules

[Roadmap](../../ROADMAP.md) · Later release · design only

Show one game per favorite team with opponent, start time or score and game status.

## Approach

Configure league and stable team IDs. Prefer a documented league feed behind a replaceable adapter. Normalize game ID, teams, scores, start instant, status and update time. Deduplicate a matchup between two favorites.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [ ] Replay a scheduled game, live score, overtime, postponement and final. Distinguish zero scores from missing values.
- [ ] Verify local kickoff across midnight and retain announced results on timeout.
- [ ] Check that two favorites in one game trigger only one request and one card.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Which league should be supported first, and what live refresh cadence does its provider permit?
