# Market watchlist

[Roadmap](../../ROADMAP.md) · Watchlist implemented · Pi display verified

Show up to four instruments with last quoted price, currency, session change and quote time.

## Approach

Configure exchange-qualified symbols or the Dow and S&P 500 index IDs. Batch requests where supported. Normalize quote instant, session, previous close and delay status. Compute change only with a valid nonzero reference close.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [x] Use synthetic quotes for two exchanges with the same ticker, mixed currencies and a missing prior close.
- [x] Check weekends, delayed quotes and a partial response. Preserve each missing symbol’s previous timestamp.
- [x] Verify a throttled batch displays stale values without rapid retries.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Use the replaceable Yahoo chart adapter, local JSON or Twelve Data with appropriate permissions. See [provider setup](../../README.md#optional-stock-watchlist). Report the supplied timestamp and session and avoid claiming live delivery when delay metadata is absent.

On the Linux development host, 91 tests and the accelerated 17-slide demo passed. A separate network check retrieved and rendered Apple, Nvidia, the Dow and the S&P 500 with previous closes. Twelve Data responses were simulated.

## Pi 3 checks · 2026-12-23

- [x] Verify the position between crypto and the clock in a 17-slide demo and encode a 480×320 RGB565 frame off-screen.
- [x] Retrieve all four live quotes and previous closes, render the slide, restore a temporary cache after engine restart and retain stale quotes during a simulated connection failure.
- [x] Confirm all four cards displayed values after crypto with the correct navigation dot and no stale indicators. The layout was confirmed readable on the physical display.
- [ ] Verify scheduled refresh and network recovery under systemd.
- [ ] Test authenticated batches if deploying Twelve Data.
