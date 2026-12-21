# Plugin contract v1

The versioned [example](../config/framedeck.example.yaml) selects built-in plugins by slide ID. Register views in config.VIEWS and construct only the requested plugins in registry.discover. Keep provider selection there. The loader rejects unknown keys, duplicate slides and invalid intervals before startup.

## Interfaces

See [contracts.py](../src/framedeck/contracts.py) and [engine.py](../src/framedeck/runtime/engine.py).

- Implement sources(view) with a tuple of unique source names. The core samples shared sources at the shortest requested refresh interval. An empty tuple indicates a wall-clock view.
- Provider.fetch(source, now) returns a dictionary of JSON-compatible fields for the renderer. Raise Retry with an optional delay for transient failures. The NWS provider owns HTTP limits and point metadata. Give new providers explicit source routing in Engine, validation and a cache namespace. The current release routes metrics to Linux and other sources to NWS.
- The core records successful Snapshot values with aware timestamps. Treat published payloads as immutable. State and render receive a fresh top-level dictionary of merged fields with stale and, when available, fetched_at. Missing sources omit their keys.
- state(view, data, now, slide) returns State with visibility, event IDs and an optional Unix expiry timestamp. It can filter the view-local dictionary before drawing. Only weather.alerts accepts severity interrupts and active_alerts.
- render(view, data, now) returns a new 480×320 Pillow RGB image. Use the shared ui helpers. Keep both rendering and state evaluation free of blocking I/O and device access. Render errors are isolated by slide. The scheduler owns priority, timing and event deduplication.

## Release-one mapping

| View | Sources | Required behavior |
| --- | --- | --- |
| weather.current | observation, hourly | Try up to six stations for usable temperature. Fall back to hourly conditions. Preserve °F, mph conversion, feels-like, direction and humidity. |
| weather.hourly | hourly | Keep 36 periods and show six columns with local times, icons and precipitation. |
| weather.daily | daily | Keep ten periods and pair daytime with following night for up to four rows. |
| weather.alerts | alerts | Show three severity-colored entries and overflow count or the confirmed clear panel. |
| clock.local, clock.world | time | Use the configured local zone and ordered world_zones with zoneinfo. |
| system.summary | metrics | Sample CPU deltas, memory, temperature, disk_path usage and uptime. Show placeholders for unavailable sensors or first CPU sample. |

The NWS adapter resolves forecast and station links from points, uses the point time zone for forecast labels and requests active alerts by coordinates. Keep the weather page numbers and dots local to the four weather views. Extract the existing dark palette, rounded panels, condition icons, typography and NWS footer into shared helpers.

To add a view, declare its source mapping, implement the adapter and pure rendering methods, register its factory and settings, and supply a synthetic fixture, failure cases, reference PNG and example configuration. Prefer free documented providers. Keep any unofficial client behind Provider.
