# Weather, clock and system acceptance

[Roadmap](../../ROADMAP.md) · v0.1 item 3 · acceptance pending

Check the seven built-in slides under changing data and prolonged offline operation.

## Approach

Start from a private test cache. Replay synthetic NWS observations with a missing first station, a missing overnight low and a failed alert fetch. Advance a test clock across DST and midnight in two zones. Feed Linux samples with a counter reset and no thermal sensor.

## Acceptance checks

- [ ] Compare weather outputs with approved references. Confirm offline cold start never claims an all-clear. Restore the provider and verify fresh timestamps.
- [ ] Verify city dates and repeated hours, CPU warm-up, sensor placeholders and disk selection.
- [ ] Run overnight on the Pi. Record RSS, CPU, cache size and missed rotations at start and finish. Investigate sustained growth.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Do the example sampling intervals leave adequate headroom while weather refreshes?
