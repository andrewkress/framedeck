# CoinGecko price watchlist

[Roadmap](../../ROADMAP.md) · Implemented · Pi display verified

Display selected assets in one quote currency with price, 24-hour change and update time.

## Approach

Configure stable CoinGecko asset IDs and quote currency. Group compatible assets into one request. Normalize by asset ID and currency, and vary displayed precision for small values.

## Integration

Follow the [plugin contract](../plugins.md). Add a synthetic fixture, a reviewed 480×320 PNG, example settings and tests together. Define source routing and cache identity explicitly. Keep blocking work off the scheduler and preserve last-good samples. Review provider terms, attribution, credential handling and rate limits before connecting live data.

## Acceptance checks

- [x] Use fixtures for a fractional price, a missing change, a zero change and two assets with similar tickers.
- [x] Switch quote currency offline and verify the old denomination is never relabeled.
- [x] Simulate HTTP 429 and partial results. Honor retry timing and preserve individual timestamps.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Use public access with an optional Demo key and one batched request every five minutes. Credit CoinGecko on the display and link from the gallery. See [setup](../../README.md#configure-prices).

On the Linux development host, 80 tests and the 16-slide simulated rotation passed. A public keyless response supplied four quotes. The adapter rendered them and restored them from a temporary cache after restart. Rate limits and key handling were simulated.

## Pi 3 verification · 2026-12-23

- [x] Render four live quotes off-screen and restore the snapshot from a temporary cache after restarting the engine.
- [x] Verify the installed service displayed the 2×2 grid after standings with four prices, no stale markers and the correct position dot. The layout was confirmed readable on the physical display.
- [ ] Observe a scheduled refresh, disconnected operation and recovery on the installed service. Check the shared indicator during an active weather alert.
- [ ] Check authenticated access if deploying with a Demo key.
