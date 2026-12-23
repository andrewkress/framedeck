# Weather, clock and system acceptance

[Roadmap](../../ROADMAP.md) · v0.1 item 3 · acceptance in progress

Check the original seven slides under changing data and prolonged offline operation.

## Approach

Start from a private test cache. Replay synthetic NWS observations with a missing first station, a missing overnight low and a failed alert fetch. Advance a test clock across DST and midnight in two zones. Feed Linux samples with a counter reset and no thermal sensor.

## Acceptance checks

**Linux development host · 35ca190**

- [x] Compare weather outputs with approved references, exercise station fallback and verify the first CPU sample is unavailable during warm-up.
**Linux development host · c6955c3**

- [x] With an empty cache and a simulated fetch failure, the alerts view displayed “Alert status unavailable” and issued no interruption.
- [ ] Verify city dates and repeated hours, CPU counter resets, sensor placeholders and disk selection.

**Pi 3 · 35ca190**

- [x] Verify the seven-slide demo rotation in memory. After reboot the physical display showed fresh timestamps on all four weather slides following startup retries.
- [ ] Run overnight on the Pi. Record RSS, CPU, cache size and missed rotations at start and finish. Investigate sustained growth.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Do the example sampling intervals leave adequate headroom while weather refreshes?
