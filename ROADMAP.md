# Roadmap

## 0 — Design review (approved)

Review [architecture decisions](ARCHITECTURE.md#review-before-distribution), [plugin boundaries](docs/plugins.md), [example settings](config/framedeck.example.yaml) and [acceptance checks](docs/testing.md). Keep the legacy installation available throughout migration.

## 1 — First functional release (implemented, Pi acceptance pending)

1. Capture weather reference images and Pi timing baselines. Build package, configuration validation, injected clocks, fixture mode, shared UI, PNG export and optional desktop preview.
2. Exercise rotation, background refresh, persistent cache, failure isolation, conditional visibility and interruptions with fake providers. Validate the packed-frame writer in memory and on the Pi.
3. Migrate all four NWS views and verify parity. Add local and world clocks, then Linux system monitoring. Verify offline recovery and resource usage.
4. Ship the systemd unit, installation and rollback instructions, license and tested sample configuration after the Pi acceptance run.

## Later releases

Add plugins individually with fixtures and provider reviews. Candidates include favorite-team scores and schedules, stock watchlists, CoinGecko cryptocurrency prices, RSS news, astronomy (moon phases, sunrise, sunset and space weather), ICS calendars and MQTT sensors or custom messages. Evaluate provider terms, credentials and rate limits before each integration. Expand framebuffer formats as additional devices become available.
