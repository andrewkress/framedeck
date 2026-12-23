# FrameDeck architecture

## Review of the existing implementation

In [weather_dashboard.py](legacy/weather_dashboard.py), main loads JSON and a last-good cache, then fetches, renders, presents and sleeps serially. Each NWS call can wait 15 seconds, including station retries. The first fetch depends on system uptime because last_fetch starts at zero. An uncached failure can display a misleading clear-alert screen.

Framebuffer.show reads device bitfields and honors stride and offsets, but calls channel three times per pixel and publishes 320 rows during conversion. This exposes intermediate work. Preparing the entire frame before writing removes that delay between rows. Driver transfer and panel refresh may still produce a visible sweep. A fast mmap copy alone cannot establish tear-free output.

## Python layout

```text
pyproject.toml
src/framedeck/
  __main__.py          CLI, signals and lifecycle
  config.py            safe YAML loading and validation
  contracts.py         provider, plugin, snapshot and frame types
  registry.py          built-in factories keyed by plugin ID
  runtime/
    engine.py          source deadlines, retries, rendering and frame store
    cache.py           versioned snapshot storage
    scheduler.py       rotation, conditions and interruptions
  fixtures/            synthetic JSON by plugin and provider
  http.py              bounded requests and retry signals
  ui/
    __init__.py        palette, fonts, icons, layout helpers
    quotes.py          shared stock and crypto cards
  display/
    __init__.py        vectorized RGB565 encoder
    framebuffer.py     ioctl, mmap and frame copy
    preview.py         optional Tk window
    gallery.py         self-contained HTML for exported slides
  plugins/
    weather.py         four weather views and alert state
    nws.py             National Weather Service adapter
    astronomy.py       daylight, Moon and space weather
    ephemeris.py       local Sun and Moon calculations
    news.py            feed processing and headline views
    sports/
      mlb.py           MLB Stats API
      nfl.py           ESPN and BALLDONTLIE
      scoreboard.py    shared schedule validation, selection and rendering
      live.py          conditional live games
      standings.py     league tables and pagination
    crypto.py          CoinGecko watchlist
    stocks.py          stock and index watchlist, file and Twelve Data providers
    yahoo.py           Yahoo Finance chart adapter
    clock.py           local and world clocks
    system.py          Linux metrics and system summary
tests/
  test_*.py            headless tests and configuration checks
  golden/              reference PNGs
  smoke.py             accelerated full rotation
  baseline.py          explicit weather reference regeneration
config/framedeck.example.yaml
deploy/framedeck.service
```

Use Pillow and requests from the existing stack, PyYAML for configuration and NumPy for packed pixels. Prefer standard-library concurrency, zoneinfo, JSON and Linux system files. Load optional Tk support only for preview. Build one process with trusted built-ins. See the [plugin specification](docs/plugins.md).

## Data and timing

1. Validate global settings and resolve configured slide IDs. Load matching cache entries before starting live refresh. Schedule an immediate first attempt even on a freshly booted Pi. Render a local status slide if nothing is ready.
2. Use two fetch workers initially, with at most one in-flight job per source and one pending refresh per source. Keep a slot available for local sampling in release one. Never wait for a future on the scheduler. Group simultaneous weather work to reuse point metadata. Keep separate successes for observation, hourly, daily and alerts.
3. Give HTTP requests connect/read timeouts (initially 3/10 seconds), bounded response sizes and a 45-second cooperative budget per job. Check remaining time between calls and chunks. Retry transient failures twice with jittered backoff (2 then 8 seconds), honoring longer Retry-After delays. Schedule retries outside workers. After exhaustion return to normal cadence. Reject malformed payloads and avoid retrying permanent client errors.
4. Publish immutable snapshots by source and revision. Persist validated weather data on a worker as JSON keyed by schema, provider, location and source. Write a temporary sibling then atomically replace. Ignore corrupt or mismatched entries. Disk failure leaves memory usable. Keep original UTC success timestamps on failure and mark stale after a missed refresh. Show unavailable for unknown alerts, and distinguish stale reports from confirmed clear conditions. Never interrupt from stale or expired alerts. Resample clock and system locally at boot.
5. A render worker evaluates plugin state, draws Pillow RGB images and packs frames ahead of selection. Invalidate on data, freshness, condition expiry or visible time changes, including the minute in weather headers. Coalesce pending work per slide, render in configuration order, and schedule another pass when inputs change during a render. Retain one completed packed frame per slide plus bounded working space. Seventeen packed frames cost about 4.98 MiB before temporary arrays and interpreter overhead.
6. The scheduler uses monotonic deadlines for durations and refreshes, aware wall time for labels and expiry. Select ready visible slides in YAML order. Skip missing frames and retain the last valid frame on render failure unless its condition expired. Updating a visible frame keeps its deadline. Poll at 150 ms on the Pi and 50 ms in Tk preview.
7. Ordinary priority is zero. A fresh qualifying event with a new ID or revision can preempt a lower priority once its frame is ready. Choose highest priority then configuration order. Deduplicate per session, recheck eligibility before display and discard expired events. After one configured duration resume at the next ordinary slide, skipping an immediate duplicate when possible. If all slides are hidden, show local status and continue refreshing.

## Output and deployment

Only the display owner opens /dev/fb1. Pass immutable frames through a latest-only mailbox so slow output cannot accumulate work. Validate ioctl dimensions, RGB offsets 11/5/0, lengths 5/6/5, normal bit order, 16 bpp, virtual bounds, stride and mapping size before writing. Reject incompatible modes with diagnostics. Use widened NumPy channels and the legacy rounding formula (value × maximum + 127) // 255, shift, combine and serialize little-endian uint16. At zero offsets and 960-byte stride, copy all 307,200 bytes into the mapping in one slice. Otherwise copy through a strided view starting at yoffset × stride + 2 × xoffset, leaving padding untouched. Skip identical frames.

Preview displays the same RGB renders on the GUI thread. Export writes each selected slide to PNG and exits. Neither imports the hardware backend. Demo injects fixture providers and a reproducible clock without touching live caches.

Use a systemd service under a dedicated account with device group access, CacheDirectory=framedeck, an optional environment file and Restart=on-failure. Start after the device appears without waiting for connectivity. On SIGTERM stop scheduling, cancel queued jobs, close the mapping and descriptor in the writer and bound shutdown via systemd. Keep the legacy service disabled while FrameDeck owns the screen.

## Review before distribution

- **Performance** — benchmark conversion, copy and physical refresh separately using the [test plan](docs/testing.md). Defer driver-specific page flipping until measured.
- **Compatibility** — RGB565 only for release one. Legacy also handles 24/32-bit and resizing. Confirm whether those paths need earlier support.
- **Fault isolation** — worker boundaries contain ordinary exceptions. A stuck native call or uncooperative plugin can still exhaust a thread. Reconsider process isolation before accepting third-party code.
- **Behavior** — confirm stale-alert treatment, interruption and resume rules, and the visual baseline. Select an open-source license before distribution.
