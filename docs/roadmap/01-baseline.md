# Weather parity and Pi timing baseline

[Roadmap](../../ROADMAP.md) · v0.1 item 1 · acceptance in progress

Quantify the software delay and visible sweep separately on the Pi 3. Preserve the original renderer and existing reference PNGs.

## Approach

Record OS, driver, resolution, stride, font and Pillow versions. Run one writer at a time using equivalent fixed demo pages. Measure legacy conversion and writes together where interleaved. Time FrameDeck rendering, encoding and copy separately.

## Acceptance checks

**Linux development host · 35ca190 · Pillow 13.0.0**

- [x] All four weather slides and the crowded alert fixture matched the reviewed PNGs pixel for pixel.
- [x] Two frozen demo exports produced identical files across all seven slides.
- [ ] Exercise the interactive desktop preview.

**Pi 3 · 35ca190 · Trixie · Pillow 11.1.0**

- [x] Verify display output on fb_ili9486 at 480×320, RGB565, 960 bytes per row. Median encoding took 13.4 ms in the in-memory smoke test. One hardware slide transition took 1.0 ms to copy into framebuffer memory. Neither measurement times the visible sweep.
- [ ] Record font versions and compare at least 30 transitions per implementation with equivalent fixtures. Report rendering, encoding and copy times where separable, median and p95 latency, CPU, peak RSS and external video timing from first to last changed row.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Which stage accounts for most of the visible delay? Use measured results before changing driver settings.
