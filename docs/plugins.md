# Plugin contract v1

The versioned [example](../config/framedeck.example.yaml) selects built-in plugins by slide ID. Register views in config.VIEWS and construct only the requested plugins in registry.discover. Keep provider selection there. The loader rejects unknown keys, duplicate slides and invalid intervals before startup.

Plugin and slide settings accept boolean enabled flags, default true. Validate the configuration before filtering. Instantiate providers only for active views. A shared source can still refresh for another enabled slide.

Reserve pixels x=449–471, y=296–314 for the shared warning triangle. With weather.alerts enabled, the engine uses its existing snapshot for every slide, including PNG export. The optional boolean plugins.weather.alert_icon defaults to true. A temporarily hidden alert slide still monitors its feed. Disabling the slide stops monitoring. Icon changes invalidate prepared frames independently of slide timing and interruption priority.

Group `mlb`, `nfl`, `live` and `standings` under `plugins.sports`. The master switch gates each feature alongside its own switch and slide switch. Each league supplies its provider and team_ids. Live Now shares enabled scoreboard feeds. Standings can run alone.

Sports slides keep their YAML IDs through scheduling and PNG export. The loader accepts the previous IDs and normalizes them before checking duplicates. Each feature under `plugins.sports` becomes a separate runtime plugin keyed by its feature name. Declare sports features in `config.VIEWS["sports"]`. Register normal factories in `registry.FACTORIES`. Live Now is created after its scoreboards.

## Naming and placement

Use the same feature name for the YAML key, Python module, fixture and tests. For a single plugin, use `plugins/<name>.py` and slide IDs of the form `<name>.<view>`. For a family of independently selectable features, follow `plugins/sports/<feature>.py`. Keep shared code in a module named for its job, such as `scoreboard.py`. Name external adapters after their provider.

Keep synthetic data under `src/framedeck/fixtures/`. Use `load_fixture("weather")` for JSON data and qualify alternate providers as in `nfl_espn.json`. A plugin that generates its own samples needs no fixture file. Add new settings to the [example](../config/framedeck.example.yaml) in deck order and include the slide in the table below. Runtime rotation follows the user's slides list.

## Interfaces

See [contracts.py](../src/framedeck/contracts.py) and [engine.py](../src/framedeck/runtime/engine.py).

- Implement sources(view) with a tuple of unique source names. The core samples shared sources at the shortest requested refresh interval. An empty tuple indicates a wall-clock view.
- Provider.fetch(source, now) returns a dictionary of JSON-compatible fields for the renderer. Raise Retry with an optional delay for transient failures. NWS, NOAA SWPC, CoinGecko and news feeds share the bounded HTTP client and retry signal. NWS owns point metadata. Give new providers explicit source routing in Engine, validation and a cache namespace. Engine routes each globally unique source name to its declaring plugin and uses one serial fetch worker per provider.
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
| astronomy.sky | planetary_kp (optional) | Compute daily solar events and current lunar phase locally. Report Kp freshness separately. |
| news.headlines | One source per active feed | Show up to three headlines per feed or in a combined view. The example uses a 72-hour cutoff. |
| sports.mlb | mlb_games | Check the MLB schedule for one to three favorites. An empty window triggers a longer lookup once per local day. Deduplicate by game ID and show local time, inning or result. |
| sports.nfl | nfl_games | Use ESPN team schedules or batch BALLDONTLIE team IDs. Show local kickoff, live status, postponement or final result. |
| sports.live | mlb_games and/or nfl_games | Share active scoreboard sources. Only show fresh in-progress favorites. |
| sports.standings | standings_nfl, standings_mlb as selected | Generate ordered pages of up to eight teams. |
| crypto.watchlist | crypto_prices | One to four assets in one currency with 24-hour change and local quote time. |
| stocks.watchlist | quotes | One to four stock prices or index levels and percentage changes from previous close. |
| clock.local, clock.world | time | Use the configured local zone and ordered world_zones with zoneinfo. |
| system.summary | metrics | Sample CPU deltas, memory, temperature, disk_path usage and uptime. Show placeholders for unavailable sensors or first CPU sample. |

The NWS adapter resolves forecast and station links from points, uses the point time zone for forecast labels and requests active alerts by coordinates. Weather header numbers count only the four weather views. Engine.render draws the bottom dots after plugin rendering and before encoding. Reserve rows 304–309 in the center of the image. Each registered slide retains its position in enabled YAML order even when temporarily hidden or interrupted. Extract the existing dark palette, rounded panels, condition icons, typography and NWS footer into shared helpers.

To add a view, declare its source mapping, implement the adapter and pure rendering methods, register its factory and settings, and supply a synthetic fixture, failure cases, reference PNG and example configuration. Prefer free documented providers. Keep any unofficial client behind Provider.

## Astronomy

The [astronomy view](../src/framedeck/plugins/astronomy.py) uses the [local calculations](../src/framedeck/plugins/ephemeris.py) on the render worker. A bounded memoization cache keys sunrise and sunset by local date, zone, latitude and longitude. The slide refreshes its clock each minute even when space weather is off. The standard-library calculations keep the Pi independent of remote ephemeris services and external data files.

Only space weather uses network access. The provider selects the newest valid nonfuture estimated_kp and converts the NOAA UTC time_tag to Unix seconds. The planetary_kp snapshot holds value and as_of. A global cache is shared across locations because the index is planetary. Invalid or regressed readings cannot overwrite a newer valid sample. The footer shows freshness separately from the Moon and daylight panels.

## News feeds

The [news plugin](../src/framedeck/plugins/news.py) hashes the configured URL to identify each source. Its cache survives feed reordering and label changes. The engine supplies stale_sources as a set of failed or expired source IDs so the renderer can mark individual rows. Each feed snapshot contains at most 40 titles, hashed deduplication keys, publication times and first-seen times. Undated items retain their first-seen time through refreshes and cache reloads.

The parser accepts up to 1 MiB per feed and rejects document type declarations, excessive nesting and oversized trees. It considers the first 200 entries, strips headline markup and ignores descriptions and media. IDs and normalized article links identify duplicate stories. If both are absent the title is the fallback key. A failed refresh leaves the prior snapshot intact. Empty valid feeds clear their own results. Retry delays respect Retry-After with a minimum of 60 seconds for transient HTTP errors.

In `per_feed` mode, News.pages expands one configured slide into ordered (slide, sources) pairs before scheduling. Each page uses its own feed and inherits the configured timing. IDs start at news.headlines and continue with news.headlines-2 through news.headlines-8. Disabled feeds consume no positions. The default for an omitted layout is `combined`. Cache identity is independent of page numbering and layout.

## Sports providers

[MLBStats](../src/framedeck/plugins/sports/mlb.py) handles `mlb_stats`. [ESPNNFL and BallDontLieNFL](../src/framedeck/plugins/sports/nfl.py) handle `espn` and `balldontlie`. Both leagues use the shared [Scoreboard](../src/framedeck/plugins/sports/scoreboard.py) for game selection, validation and display. Each league takes a provider and team_ids. Both default off in the example. Each has its own source, cache, worker and cadence. Only the BALLDONTLIE adapter reads BALLDONTLIE_API_KEY. The ESPN adapter uses public team schedules with different team IDs. All schedule adapters return games with an integer id, aware ISO start, phase (scheduled, live, final or inactive), display status and away/home objects with integer id, name and nullable score. The core records the fetch timestamp separately. The cache identity includes schema version, provider, league, ordered favorites and timezone. When the new `mlb_games` cache is absent, the loader can restore the previous `games` snapshot with its original timestamp. An empty games list is valid. Incomplete responses and invalid values retain the previous snapshot.

[LiveGames](../src/framedeck/plugins/sports/live.py) subscribes to enabled scoreboards without owning their requests, caches or workers. Its refresh interval caps the normal league interval near kickoff or first pitch and during play. Cached startup data requires a successful refresh before a game can be called live. The view filters stale sources independently. A hidden live view returns no image and is omitted from the export gallery.

## Standings

The [standings plugin](../src/framedeck/plugins/sports/standings.py) expands each group into a stable ID such as `sports.standings.nfc-north`. When show_all is enabled, subsequent pages use suffixes -2 through -4. Every page for one league shares its provider, cache and polling interval. Duration can be set per group. The feed supplies conference membership and the plugin maps team codes to divisions. Reject incomplete rosters, mixed seasons and invalid records before replacing cached data. Review division membership if the league realigns. See [configuration](../README.md#standings).

## Market cards

Use [QuoteCard and draw_quotes](../src/framedeck/ui/quotes.py) for one to four ordered instruments. The renderer sizes cards by configured count and reserves the shared header and footer. Supply a formatted price, individual currency, localized timestamp, percentage change, period label and optional status. Pass a missing price to preserve a slot. Each plugin defines its own comparison period and freshness rules.

## Crypto provider

The [CoinGecko adapter](../src/framedeck/plugins/crypto.py) accepts a mapping of asset IDs to ticker labels and one quote currency. The provider returns currency and a crypto_prices dictionary keyed by ID. Each row includes a nonnegative price, nullable change in percentage points, provider timestamp in Unix seconds and boolean stale flag.

The fetch worker merges a partial response with the previous snapshot. Live quotes more than one minute ahead of the request time are ignored. Missing, invalid or regressed rows retain their timestamps and are marked stale. An unusable batch leaves the cache untouched. Cache identity includes provider, schema, currency, sorted asset IDs and timezone. Transient failures wait at least 60 seconds before retrying and honor longer Retry-After values. See [watchlist setup](../README.md#configure-prices).

## Stock providers

The [stock plugin](../src/framedeck/plugins/stocks.py) accepts a quotes mapping keyed by TICKER:EXCHANGE or a supported index ID. [YahooChart](../src/framedeck/plugins/yahoo.py) checks the returned ticker and exchange or index type. It uses regularMarketTime, regularMarketPrice and chartPreviousClose. QuoteFile supports both indexes and listings. TwelveData supports listings only. See the [local JSON format](../README.md#local-json-without-an-api-key) for fields. The TwelveData adapter uses last_quote_at and matches returned symbols and exchanges together. Never infer live delivery from the session. The example disables the watchlist by default.

The fetch worker merges rows with the previous immutable snapshot. Missing, older, invalid or future-dated rows (over 60 seconds ahead) keep their previous time and are marked stale. An entirely unusable live batch leaves the previous cache intact. Cache identity includes schema version, source provider, file path, sorted watchlist and timezone. Credentials never enter this identity. Throttled requests defer retries for at least 60 seconds and respect longer Retry-After delays.
