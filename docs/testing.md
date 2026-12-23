# Testing strategy

Run from the project root with the dependencies in README.md.

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 tests/smoke.py
systemd-analyze verify deploy/framedeck.service
```

The smoke test runs one accelerated seventeen-slide demo rotation with news, sports, standings, crypto and stocks enabled and an in-memory writer, checks both scoreboards follow news, measures encoder time and samples real Linux metrics. Reference PNGs were generated with Pillow 13.0.0 and DejaVu Sans on Debian. Only run tests/baseline.py when deliberately reviewing all reference images and fixtures/weather.json. Font rasterization can vary between distributions. The following checklist includes future coverage and manual acceptance criteria. Default tests run headlessly with temporary directories, fake clocks and injected transports. Fail unexpected network and device access.

## Automated checks

- Check the example, slide catalog, plugin modules, factories and documented view IDs together in `tests/test_structure.py`. Verify all demo providers load from a clean package installation after moving fixtures.

- Load the example and negative cases for YAML types, zones, IDs, unknown providers, missing environment variables and nonpositive intervals. Verify disabled plugins never initialize.
- Advance fake monotonic time through rotation, independently due sources, shared-source coalescing, clock corrections, DST, hidden views, ties, duplicate events, expiry, preemption and resumption. Block a fake provider while asserting other slides still advance on time.
- Simulate timeouts, throttling, bad JSON, partial station failure, disk errors, corrupt caches, location changes and offline restarts. Verify last-good values and timestamps survive. Test empty, missing, stale and expired alerts separately. Inject exceptions in initialization, fetch, state and render.
- Test clock zones and system metrics from synthetic Linux file samples, including CPU counter resets and absent thermal sensors. Run demo twice with frozen time and verify identical PNGs and untouched live cache.
- Compare packed bytes with an independent scalar implementation of legacy rounding over all channel values and random pixels. Red, green and blue must yield hex 00 f8, e0 07 and 1f 00. Test padded stride, nonzero offsets, undersized maps and invalid bitfields with guarded memory. Assert one writer, bounded queues and cleanup on shutdown.

## Visual migration gate

Before moving drawing code, load the legacy module read-only without calling main. Pass synthetic configuration, fixed data and a fixed aware datetime to render for pages 0–3. Pin process timezone, locale, Pillow and DejaVu font versions. Save reviewed PNGs under tests/golden/. Include clear and crowded alerts, long labels, missing observations, wind units and missing nights. Require pixel equality in the pinned environment. Review difference images for intentional changes such as unknown alert status. Never auto-approve new baselines.

## Pi acceptance

On the target Pi, run one writer at a time. Compare identical alternating demo pages under legacy and FrameDeck over at least 30 transitions. Record median and p95 render, encode and mmap-copy times separately, CPU and peak RSS. Use external video to measure first-to-last visible row changes. Verify colors, orientation, clipping and absence of incremental Python row writes. Report residual sweep separately from software speedup.

Cold boot through systemd without a desktop, first with no network or cache, then with a populated cache. Restore connectivity, verify refresh and interrupt behavior, restart and stop cleanly. Run overnight and check memory, missed deadlines, cache growth and journal errors. Record hardware results before release.

## Astronomy references

- Check [Chicago, March 2026](https://www.timeanddate.com/sun/usa/chicago?month=3&year=2026) on both sides of the spring clock change. Allow two minutes for the approximate solar model. Compare [Tromsø in June](https://www.timeanddate.com/sun/norway/tromso?month=6&year=2026) and [December](https://www.timeanddate.com/sun/norway/tromso?month=12&year=2026) for continuous daylight and darkness.
- The model uses [USNO approximate solar coordinates](https://aa.usno.navy.mil/faq/sun_approx) and a −0.833° solar-center altitude. It brackets crossings at two-minute intervals, so very brief grazing events near the polar circles may be missed.
- Compare the four December 2026 [USNO phase instants](https://aa.usno.navy.mil/calculated/moon/phases?year=2026) against the simplified lunar phase formula from Jean Meeus, Astronomical Algorithms, chapter 48. Allow two percentage points for illumination at each primary phase. Names use a six-degree window on each side of the primary phase.
- Simulate missing, invalid, out-of-order and expired NOAA estimates, then confirm the rest of the slide still renders. Verify that disabling space weather never creates the provider.

## News

Test per-feed recovery, deduplication, malformed XML and headline expiry using synthetic feeds. Check the [NASA](../tests/golden/news-nasa.png) and [BBC World](../tests/golden/news-world.png) pages in the ten-slide demo and the [combined view](../tests/golden/news.png) separately and verify the shared warning icon using a synthetic alert.

## Sports

Use synthetic schedules for MLB and both NFL adapters. Verify local times, unannounced kickoffs, live and final scores, duplicated matchups, offline recovery and offseason lookups. Test grouped and legacy scoreboard and Live Now settings, duplicate slide aliases and the master switch with grouped standings. Verify the MLB adapter restores earlier cached schedules during an offline upgrade. Check the exported `sports.*` filenames, both league switches and compare the scoreboards in the full seventeen-slide demo.

Verify [Live now](../tests/golden/live.png) with one and both league fixtures, a failed feed, restored cache, warmup, final scores and score updates while on screen. Check the regular rotation and exported gallery skip inactive games.

## Standings

Compare the synthetic division and top-eight previews at 480×320. Verify rank continuity on extra pages, eight-team limits, shared requests, duplicate rejection and fallback to the last complete season snapshot. Verify standings alone, with both scoreboards disabled, and with the legacy top-level format. Confirm both formats share cache paths.

## Cryptocurrency

Compare the [single-slide fixture](../tests/golden/crypto.png) and the full deck. Render one through four cards and verify missing quotes keep their slots. Confirm that dots and alert indicators leave attribution visible. Test disabled discovery, currency isolation, partial batches, future and regressed timestamps, stale rows, throttling and offline restarts. Use mocked credentials only.

## Stocks

Check [stock cards](../tests/golden/stocks.png) and the two-row navigation dots in the full rotation. Test missing prices, index identity and points, exchange collisions, stale quotes, offline restarts, delayed and closed sessions, disabled discovery and throttling. Keep network tests separate from fixture runs.
