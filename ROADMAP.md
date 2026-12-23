# Roadmap

## 0 — Design review (approved)

Review [architecture decisions](ARCHITECTURE.md#review-before-distribution), [plugin boundaries](docs/plugins.md), [example settings](config/framedeck.example.yaml) and [acceptance checks](docs/testing.md). Keep the legacy installation available throughout migration.

## 1 — First functional release (deployed on Pi, acceptance in progress)

1. [Acceptance checklist](docs/roadmap/01-baseline.md) — Capture weather reference images and Pi timing baselines. Build package, configuration validation, injected clocks, fixture mode, shared UI, PNG export and optional desktop preview.
2. [Acceptance checklist](docs/roadmap/02-runtime.md) — Exercise rotation, background refresh, persistent cache, failure isolation, conditional visibility and interruptions with fake providers. Validate the packed-frame writer in memory and on the Pi.
3. [Acceptance checklist](docs/roadmap/03-plugins.md) — Migrate all four NWS views and verify parity. Add local and world clocks, then Linux system monitoring. Verify offline recovery and resource usage.
4. [Acceptance checklist](docs/roadmap/04-release.md) — Ship the systemd unit, installation and rollback instructions, license and tested sample configuration after the Pi acceptance run.

## Astronomy

The [astronomy slide](docs/roadmap/astronomy.md) follows weather alerts in the example configuration. Existing installations need the [configuration update](README.md#astronomy-slide).

## News

[RSS and Atom headlines](docs/roadmap/news.md) are available after astronomy. [Enable news](README.md#optional-news-headlines) to include the slide.

## Sports

Independent [MLB and NFL slides](docs/roadmap/sports.md) follow news. See [scoreboard configuration](README.md#optional-sports-scoreboards).

[Standings](README.md#standings) support NFL and MLB groups, with optional additional pages.

## Later releases

Add plugins individually with fixtures and provider reviews. Candidates include stock watchlists, CoinGecko cryptocurrency prices, ICS calendars and MQTT sensors or custom messages. Evaluate provider terms, credentials and rate limits before each integration. Expand framebuffer formats as additional devices become available.
