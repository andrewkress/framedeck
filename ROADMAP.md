# FrameDeck roadmap

## v0.1 — Deployed on Pi, acceptance in progress

The [architecture review](ARCHITECTURE.md#review-before-distribution) is approved. The Pi 3 runs FrameDeck under systemd on a 480×320 RGB565 display. A tagged release and license selection are still pending.

### Available on main

| Feature | Current behavior |
| --- | --- |
| [Core](docs/roadmap/02-runtime.md) | Background refresh, persistent cache, pre-rendered slides, conditional rotation, priority interruptions and a single framebuffer writer. Position dots and the weather alert indicator work across the deck. |
| [Weather, clock and system](docs/roadmap/03-plugins.md) | Four NWS views, local and world clocks, and Linux system metrics. |
| [Astronomy](docs/roadmap/astronomy.md) | Moon phase, daylight and NOAA Kp follow weather in the [example configuration](config/framedeck.example.yaml). See [upgrade instructions](README.md#astronomy-slide). |
| [News](docs/roadmap/news.md) | [Optional RSS and Atom feeds](README.md#optional-news-headlines) share one slide or get one slide per feed. Visual refinements are deferred. |
| [Sports](docs/roadmap/sports.md) | Independent [MLB and NFL scoreboards](README.md#optional-sports-scoreboards), a conditional [Live Now slide](README.md#live-now) and [standings](README.md#standings) with optional pagination. |
| [Cryptocurrency](docs/roadmap/crypto.md) | The optional [CoinGecko watchlist](README.md#optional-cryptocurrency-watchlist) shows one to four adaptive cards. The four-card layout was verified on the Pi. |
| [Stocks and indexes](docs/roadmap/stocks.md) | The optional [watchlist](README.md#optional-stock-watchlist) supports Yahoo Finance, local JSON and Twelve Data. The four-card layout was verified on the Pi after crypto. |

### Remaining acceptance work

1. [Display baseline](docs/roadmap/01-baseline.md) — Exercise desktop preview and compare 30 transitions per implementation, including visible sweep timing.
2. [Runtime](docs/roadmap/02-runtime.md) — Verify primary colors and orientation. Check the shared indicator during a real weather alert.
3. [Plugins](docs/roadmap/03-plugins.md) — Check clock and system edge cases and measure overnight resource use and rotation reliability. Track [live game checks](docs/roadmap/sports.md) separately as games occur.
4. [Release](docs/roadmap/04-release.md) — Test disconnected boots, recovery and rollback. Keep the legacy installation available. Document limitations, choose a license and inspect the release archive.

## Unmerged work

These local branches contain implementations and tests. Integrate one at a time against current main. Keep each plugin independently switchable, review provider terms and credentials, and verify caching, shared indicators and Pi resource use against the [plugin contract](docs/plugins.md) and [test plan](docs/testing.md).

| Branch | Draft scope | Integration focus |
| --- | --- | --- |
| `draft/calendar` | Merged, paginated agenda from up to eight read-only ICS feeds | Private feed URLs, Busy labels and deduplication across original calendar sources |
| `draft/mqtt` | Read-only sensors and messages using optional Paho | TLS, stale readings and memory use under sustained broker traffic |

`draft/framebuffer-formats` is a design proposal. Select a second device and verify its pixel layout and stride before extending the writer.
