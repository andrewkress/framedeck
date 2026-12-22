# Moon, daylight and space weather

[Roadmap](../../ROADMAP.md) · Later release · design only

Combine lunar phase, local sunrise and sunset with a separately timestamped space-weather reading.

## Approach

Use coordinates, IANA zone and local date for daylight calculations. Compare a small local ephemeris library with a documented service. Isolate the space-weather feed on its own refresh schedule.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [ ] Check known dates against reviewed reference values, including a DST transition and a polar day with no sunset.
- [ ] Invalidate daylight at local midnight and after location changes.
- [ ] Simulate an expired space-weather reading and confirm lunar and solar fields remain usable.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Choose a space-weather measure, its source, units and acceptable age before labeling the panel.
