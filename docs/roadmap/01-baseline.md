# Weather parity and Pi timing baseline

[Roadmap](../../ROADMAP.md) · v0.1 item 1 · acceptance pending

Quantify the software delay and visible sweep separately on the Pi 3. Preserve the original renderer and existing reference PNGs.

## Approach

Record OS, driver, resolution, stride, font and Pillow versions. Run one writer at a time using equivalent fixed demo pages. Measure legacy conversion and writes together where interleaved. Time FrameDeck rendering, encoding and copy separately.

## Acceptance checks

- [ ] Compare all four weather views and crowded alerts against the reviewed PNGs. Flag every difference for review.
- [ ] Collect at least 30 transitions per implementation. Report median and p95 timings, CPU and peak RSS, plus external video timing from first to last changed row.
- [ ] Export the frozen demo twice and compare PNGs. Exercise preview separately on a desktop.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Which stage accounts for most of the visible delay? Use measured results before changing driver settings.
