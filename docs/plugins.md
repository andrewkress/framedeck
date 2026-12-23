# Plugin contract v1

The versioned [example](../config/framedeck.example.yaml) selects built-in plugins by slide ID. Register views in config.VIEWS and construct only the requested plugins in registry.discover. Keep provider selection there. The loader rejects unknown keys, duplicate slides and invalid intervals before startup.

Plugin and slide settings accept boolean enabled flags, default true. Validate the configuration before filtering. Instantiate providers only for active views. A shared source can still refresh for another enabled slide.

Reserve pixels x=449–471, y=296–314 for the shared warning triangle. With weather.alerts enabled, the engine uses its existing snapshot for every slide, including PNG export. The optional boolean plugins.weather.alert_icon defaults to true. A temporarily hidden alert slide still monitors its feed. Disabling the slide stops monitoring. Icon changes invalidate prepared frames independently of slide timing and interruption priority.

## Interfaces

See [contracts.py](../src/framedeck/contracts.py) and [engine.py](../src/framedeck/runtime/engine.py).

- Implement sources(view) with a tuple of unique source names. The core samples shared sources at the shortest requested refresh interval. An empty tuple indicates a wall-clock view.
- Provider.fetch(source, now) returns a dictionary of JSON-compatible fields for the renderer. Raise Retry with an optional delay for transient failures. NWS and NOAA SWPC share the bounded HTTP client and retry signal. NWS owns point metadata. Give new providers explicit source routing in Engine, validation and a cache namespace. Engine routes each globally unique source name to its declaring plugin and uses one serial fetch worker per provider.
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
| astronomy.sky | planetary_kp (optional) | Compute daily solar events and current lunar phase locally. Report Kp freshness separately. |
| system.summary | metrics | Sample CPU deltas, memory, temperature, disk_path usage and uptime. Show placeholders for unavailable sensors or first CPU sample. |

The NWS adapter resolves forecast and station links from points, uses the point time zone for forecast labels and requests active alerts by coordinates. Weather header numbers count only the four weather views. Engine.render draws the bottom dots after plugin rendering and before encoding. Reserve rows 304–309 in the center of the image. Each registered slide retains its position in enabled YAML order even when temporarily hidden or interrupted. Extract the existing dark palette, rounded panels, condition icons, typography and NWS footer into shared helpers.

To add a view, declare its source mapping, implement the adapter and pure rendering methods, register its factory and settings, and supply a synthetic fixture, failure cases, reference PNG and example configuration. Prefer free documented providers. Keep any unofficial client behind Provider.

## Astronomy

The [astronomy view](../src/framedeck/plugins/astronomy.py) uses the [local calculations](../src/framedeck/plugins/ephemeris.py) on the render worker. A bounded memoization cache keys sunrise and sunset by local date, zone, latitude and longitude. The slide refreshes its clock each minute even when space weather is off. The standard-library calculations keep the Pi independent of remote ephemeris services and external data files.

Only space weather uses network access. The provider selects the newest valid nonfuture estimated_kp and converts the NOAA UTC time_tag to Unix seconds. The planetary_kp snapshot holds value and as_of. A global cache is shared across locations because the index is planetary. Invalid or regressed readings cannot overwrite a newer valid sample. The footer shows freshness separately from the Moon and daylight panels.
