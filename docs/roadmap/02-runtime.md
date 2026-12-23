# Rotation, recovery and framebuffer acceptance

[Roadmap](../../ROADMAP.md) · v0.1 item 2 · acceptance in progress

Verify that a blocked provider cannot delay a ready slide and that the writer respects device bounds.

## Approach

Use a fake monotonic clock, a stalled HTTP transport and a guarded mapping. Exercise a fresh severe alert during rotation, then replay the same revision, expire it and remove all visible slides.

## Acceptance checks

**Linux development host · 35ca190**

- [x] Verify rotation during a stalled fetch, one alert interruption, ordered resumption, hidden views and an empty selection. An injected weather render failure left the clock available.
- [x] Simulate HTTP 429 and an offline restart. The hourly snapshot retained its timestamp and stale alerts could not interrupt.
- [x] Check RGB565 conversion, offsets, padding, short mappings and the ILI9486 nonstandard flag.

**Pi 3 · 35ca190**

- [x] Run with one active writer and verify slide changes on /dev/fb1. The temporary demo exited and the live run took over.
- [ ] Confirm orientation and color order with a dedicated primary-color test pattern.

**Shared indicators · 125b80c and 58764ea**

- [x] On the Pi display, the selected dot advanced through positions three, four and five across the weather and astronomy boundary.
- [x] Synthetic alerts exercised red, amber and gray indicators across eight slides, including stale data and expiry. Four alert tests passed off-screen on the Pi.
- [x] With no active alert, the Pi display showed no triangle on slides three and four.
- [ ] During a real NWS alert, check the indicator on weather and non-weather slides and verify it clears after expiry.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Record simulated results separately from device checks. Which failures require a service restart?
