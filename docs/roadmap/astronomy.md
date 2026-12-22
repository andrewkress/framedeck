# Moon, daylight and space weather

[Roadmap](../../ROADMAP.md) · Implemented · Pi acceptance pending

Combine lunar phase, local sunrise and sunset with a separately timestamped space-weather reading.

## Approach

Use coordinates, IANA zone and local date for daylight calculations. Compare a small local ephemeris library with a documented service. Isolate the space-weather feed on its own refresh schedule.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [x] Check known dates against reviewed reference values, including a DST transition and a polar day with no sunset.
- [x] Invalidate daylight at local midnight and after location changes.
- [x] Simulate an expired space-weather reading and confirm lunar and solar fields remain usable.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Use the unitless NOAA SWPC estimated planetary Kp index with a five-minute poll and 15-minute freshness limit. See [configuration](../../README.md#space-weather). The local Sun and Moon model avoids an extra dependency, remote requests for coordinates and ephemeris downloads. The tradeoff is approximate timing and illumination.

On the Linux development host, the implementation based on 5acb68e passed 24 tests and an eight-slide in-memory rotation. The public NOAA response parsed successfully. The device display and Pi performance remain untested.
