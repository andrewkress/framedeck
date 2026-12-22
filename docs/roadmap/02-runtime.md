# Rotation, recovery and framebuffer acceptance

[Roadmap](../../ROADMAP.md) · v0.1 item 2 · acceptance pending

Verify that a blocked provider cannot delay a ready slide and that the writer respects device bounds.

## Approach

Use a fake monotonic clock, a stalled HTTP transport and a guarded mapping. Exercise a fresh severe alert during rotation, then replay the same revision, expire it and remove all visible slides.

## Acceptance checks

- [ ] Confirm independent rotation, single interruption, ordered resumption and fallback status. Inject a renderer exception and verify unaffected views continue.
- [ ] Simulate throttling and offline restart. Verify last-good data and timestamp survive and stale alerts never preempt.
- [ ] Check primary colors, offsets, padding and short mappings in memory. On /dev/fb1 verify orientation, color order and clean stop with one writer.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Record simulated results separately from device checks. Which failures require a service restart?
