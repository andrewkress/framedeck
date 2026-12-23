# RSS headlines

[Roadmap](../../ROADMAP.md) · RSS and Atom implemented · Pi display verified

Render three readable headlines with source and age. Keep the device free of article downloads.

## Approach

Configure feed labels and URLs. Fetch bounded responses in workers, parse RSS as untrusted input and render plain text. Deduplicate by item ID or canonical link and keep independent feed caches.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [x] Test duplicate items, absent dates, escaped markup, Unicode and a very long title.
- [x] Reject oversized or malformed XML and external entity resolution. A failed feed must leave healthy feeds visible.
- [x] Verify chronological ordering and that stale items retain source and age.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Use a configurable 72-hour cutoff from publication or first observation for undated stories. The example polls NASA and BBC World every 15 minutes. See the [setup guide](../../README.md#optional-news-headlines).

## Pi 3 verification · af25596

- [x] Parse ten live NASA items and 27 BBC World items. Each feed supplied three recent headlines.
- [x] Verify three cards per feed on the physical display. Slides six and seven appeared 15 seconds apart in configuration order.
