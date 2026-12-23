# FrameDeck v0.1

FrameDeck defaults to eight 480×320 slides on a Linux RGB565 framebuffer. The weather plugin uses the National Weather Service for current conditions, six hourly periods, daily highs and lows, and local alerts. The clock shows local time and up to four world cities. The system monitor samples CPU, memory, disk, temperature and uptime. After weather alerts, a 15-second astronomy slide shows local daylight, the lunar phase and space weather.

Optional slides include [RSS and Atom headlines](#optional-news-headlines), [MLB and NFL scoreboards](#optional-sports-scoreboards), [live games](#live-now), [standings](#standings), a [CoinGecko watchlist](#optional-cryptocurrency-watchlist) and a [stock watchlist](#optional-stock-watchlist). Start with the [offline demo](#try-the-demo) or [install the systemd service](#install-the-systemd-service).

The bottom dots show your position across the whole deck. The cyan dot follows the current slide. Disabled slides drop out, while temporarily hidden slides keep their place. Weather header numbers count the four weather pages separately.

When an NWS alert is active, a small triangle appears at the bottom right of every slide. Red means Severe or Extreme, amber covers other severities, and gray marks an unexpired cached alert when the feed is stale. Check the alerts slide for details. A missing icon can also mean alert data is unavailable. Set `plugins.weather.alert_icon: false` to hide the triangle without changing interruptions.

## Try the demo

From the project root on Raspberry Pi OS Trixie or Debian, install the headless dependencies and generate a preview.

```sh
sudo apt install python3-pil python3-numpy python3-requests python3-yaml fonts-dejavu-core tzdata
PYTHONPATH=src python3 -m framedeck -c config/framedeck.example.yaml --demo --export exports
```

Open **exports/index.html** in a browser. It cycles through eight snapshots at the configured durations. Use the arrow keys or buttons to skip ahead. The page embeds the PNGs and works offline. Re-export to refresh its contents. Each PNG is also saved separately. Export includes hidden weather slides for inspection, skips inactive live games and overwrites matching files.

For a running desktop window, install python3-tk and python3-pil.imagetk and use **--preview** in place of **--export exports**. Escape closes the window. The GUI is optional. On other systems with Python 3.11+ and Tk available, install with `python3 -m pip install .` in a virtual environment and use `framedeck` instead of `PYTHONPATH=src python3 -m framedeck`.

Demo uses a fixed Chicago weather fixture, synthetic system metrics and a clock starting at 2 PM Central on December 18, 2026. It never calls NWS or writes live caches.

## Astronomy slide

The [example YAML](config/framedeck.example.yaml) places `astronomy.sky` between `weather.alerts` and `clock.local`. Existing configurations keep their slide order until you add the astronomy plugin block and slide entry. Restart FrameDeck to apply changes.

You can turn any plugin or slide off with `enabled: false`. Omitted switches default to true. Disabled entries are still validated. Keep at least one active slide. Turning off weather leaves its configured location available to astronomy without starting the weather provider.

### Preview without the Pi

```sh
PYTHONPATH=src python3 -m framedeck --demo -c config/framedeck.example.yaml --export exports/astronomy
```

Open **exports/astronomy/index.html**. The Moon and daylight estimates use the demo clock. The space-weather reading is synthetic.

![Astronomy slide using Chicago coordinates](tests/golden/astronomy.png)

### Location and accuracy

The slide inherits weather coordinates and location_name. To use a different location or omit the weather configuration, specify latitude, longitude and optionally location_name under astronomy. Use east-positive longitude and set the dashboard timezone to the corresponding IANA zone.

Sunrise, sunset, daylight duration and Moon illumination are calculated locally. Daylight updates at local midnight. Times assume a level horizon and standard atmospheric refraction. Terrain, elevation and atmospheric conditions can shift actual events. The moon graphic uses a conventional hemisphere orientation and shows approximate illumination. It does not predict the disk's exact tilt in the sky. See [reference checks](docs/testing.md#astronomy-references).

### Space weather

The optional footer shows [NOAA SWPC's estimated planetary Kp](https://www.swpc.noaa.gov/products/planetary-k-index), a unitless 0–9 measure of geomagnetic activity over a three-hour interval. The timestamp is the estimate time in the dashboard timezone. This global index alone cannot predict aurora visibility at your location.

The example polls the public [NOAA feed](https://services.swpc.noaa.gov/json/planetary_k_index_1m.json) every five minutes with no credentials. Set refresh_seconds on astronomy.sky to change that cadence. The last successful estimate stays cached. The display replaces its value with Stale on a failed refresh or once it reaches space_weather.max_age_minutes (15 by default). Set `plugins.astronomy.space_weather.enabled` to false to remove the footer and run this plugin entirely offline.

## Optional news headlines

Set `plugins.news.enabled` to true in a private copy of the [example configuration](config/framedeck.example.yaml). For an older configuration, copy both the news block under plugins and the news.headlines entry after astronomy.sky and before clock.local under slides. Restart FrameDeck to apply changes. The example uses [NASA](https://www.nasa.gov/rss-feeds/) and [BBC World](https://feeds.bbci.co.uk/news/world/rss.xml). Neither feed needs a key.

Set `plugins.news.layout` to `per_feed` for one slide per enabled feed in YAML order. NASA and BBC World each show up to three headlines for 15 seconds. Add or disable feeds in the list and keep just one `news.headlines` slide entry. Use `combined` for three headlines total, deduplicated across feeds. Older configurations without a layout keep the combined view.

Every plugin, slide and news feed has an independent boolean enabled switch. Omitting it means true. Disabled entries still undergo validation. Turning off news or its slide stops all feed requests. To pause one feed, set enabled to false on that feed and keep another active. To pause all feeds, turn off the plugin. Keep at least one slide enabled.

### Preview with synthetic data

```sh
mkdir -p exports
sed '/^  news:$/,+1s/enabled: false/enabled: true/' config/framedeck.example.yaml > exports/news-demo.yaml
PYTHONPATH=src python3 -m framedeck --demo -c exports/news-demo.yaml --export exports/news
```

Open **exports/news/index.html**. Demo mode uses the configured source labels with fictional headlines and makes no feed requests.

![NASA slide with synthetic headlines](tests/golden/news-nasa.png)
![BBC World slide with synthetic headlines](tests/golden/news-world.png)

### Choose your feeds

Use one to eight distinct, direct HTTPS URLs for RSS 2.0 or Atom feeds. The label appears above each headline. Choose public feeds you trust and follow each publisher's terms, attribution and polling guidance. Redirects are disabled, so enter the final feed URL. FrameDeck downloads only the feed, never linked articles, images or enclosures.

The example checks each feed every 900 seconds. The three newest distinct headlines appear with their source and age. In combined mode, healthy feeds get priority over cached fallback rows. If a feed fails, its last successful headlines can fill remaining space and carry a Cached label. Each feed has its own cache and retry schedule. Set max_age_hours to a positive whole number to change the 72-hour cutoff. Undated entries appear after dated entries and expire relative to when first seen.

## Optional sports scoreboards

Set `plugins.sports.mlb.enabled` or `plugins.sports.nfl.enabled` to true in the [example](config/framedeck.example.yaml). Both leagues start off. The parent switch `plugins.sports.enabled` pauses both scoreboards, Live Now and grouped standings while preserving individual settings.

```yaml
plugins:
  sports:
    enabled: true
    mlb:
      enabled: true
      provider: mlb_stats
      team_ids: [158]
    nfl:
      enabled: true
      provider: espn
      team_ids: [9]
    live:
      enabled: true
    standings:
      enabled: true
      groups: [NFC North, NFC]
slides:
  - {id: sports.mlb, duration_seconds: 15, refresh_seconds: 300}
  - {id: sports.nfl, duration_seconds: 15, refresh_seconds: 300}
  - {id: sports.live, duration_seconds: 15, refresh_seconds: 60}
  - {id: sports.standings, duration_seconds: 15, refresh_seconds: 1800}
```

Existing configurations still work. To migrate, move the old MLB settings under `plugins.sports.mlb` and the old top-level NFL settings under `plugins.sports.nfl`. Keep each league's switch and remove both `league` fields. Rename `sports.scores` to `sports.mlb` and `nfl.scores` to `sports.nfl` in the slides list. Restart FrameDeck after editing.

Exports use the slide IDs as filenames, including `sports.mlb.png`, `sports.nfl.png` and `sports.live.png`. Each standings page adds its group name, such as `sports.standings.nfc-north.png`. Update scripts that read the old filenames.

Each scoreboard displays for 15 seconds after news and refreshes every five minutes. Times use the configured local zone. Scores may be delayed. The footer shows the last successful fetch.

With one favorite, each slide shows up to three games, prioritizing live play and including a recent result when available. With two or three favorites, the slide chooses one game per team and combines shared matchups. Visitors appear above the home team. Preview the scoreboards and Live Now with fictional results.

```sh
mkdir -p exports
sed -E -e '/^    (mlb|nfl):$/,+1s/enabled: false/enabled: true/' -e '/^  news:$/,+1s/enabled: false/enabled: true/' config/framedeck.example.yaml > exports/sports-demo.yaml
PYTHONPATH=src python3 -m framedeck --demo -c exports/sports-demo.yaml --export exports/sports
```

### Live now

The optional `sports.live` slide follows the two scoreboards. It appears during normal rotation only when a fresh league response reports a favorite playing. The regular scoreboards keep their spots. A single game gets the whole slide. Simultaneous games share it. The navigation dot stays reserved between games.

![Simulated simultaneous games](tests/golden/live.png)

Live Now requires at least one enabled scoreboard. Set `plugins.sports.live.enabled` to false to keep the regular scoreboards and their normal polling intervals. To update an older configuration, move `plugins.live` under `plugins.sports` and rename the slide from `live.games` to `sports.live`.

The slide reuses each league's score request. With the example settings, polling accelerates from five minutes to one minute for that league during play and near a scheduled start (15 minutes before through one hour after). A scheduled time alone never activates the slide. The display uses provider updates and does not count down the game clock locally. A failed, overdue or unconfirmed cached feed cannot supply a live game. The slide disappears once no fresh games remain.

### Standings

Standings work independently of the scoreboards. Set `plugins.sports.standings.enabled` to true and include one `sports.standings` entry under `slides`, as in the [example](config/framedeck.example.yaml). Each enabled group occupies one slide by default, in list order. Divisions show every team. Larger groups show the top eight. Use `show_all: true` to add pages of eight teams per group. A group setting overrides the plugin default.

```yaml
plugins:
  sports:
    standings:
      enabled: true
      show_all: false
      groups:
        - NFC North
        - {group: NFC, show_all: true, duration_seconds: 20}
        - NL Central
        - {group: MLB, enabled: false}
slides:
  - {id: sports.standings, duration_seconds: 15, refresh_seconds: 1800}
```

This example gives NFC North and NL Central one page each and the NFC two pages. Merge the standings block into your existing `sports` section and restart FrameDeck. Older configurations with `plugins.standings` and `standings.table` still work. To migrate, move the block under `plugins.sports` and rename the slide to `sports.standings`. Each league refreshes once per interval regardless of its number of pages.

| League | Conference or league within MLB | Division names |
|---|---|---|
| NFL | AFC, NFC | Append North, South, East or West to AFC or NFC |
| MLB | AL, NL | Append East, Central or West to AL or NL |

Use `NFL` or `MLB` for all teams in that sport. The unofficial [NFL](https://site.api.espn.com/apis/v2/sports/football/nfl/standings?type=2) and [MLB](https://site.api.espn.com/apis/v2/sports/baseball/mlb/standings?type=2) feeds require no credentials. Tables sort by regular-season winning percentage, counting an NFL tie as half a win. Equal percentages retain feed order. Ranks can differ from official playoff seeding and tiebreakers. DIFF is points or runs scored minus those allowed. The displayed year identifies the season.

![NFC North with sample records](tests/golden/standings-north.png)
![NFC top eight with sample records](tests/golden/standings-nfc.png)

### MLB scoreboard

The example follows Milwaukee (158). Set `team_ids` to one through three distinct [MLB IDs](https://statsapi.mlb.com/api/v1/teams?sportId=1). The normal schedule spans yesterday through three days ahead. If empty, FrameDeck checks the next 120 days for upcoming games.

![Synthetic Brewers schedule](tests/golden/mlb.png)

The replaceable adapter uses the [MLB schedule endpoint](https://github.com/toddrob99/MLB-StatsAPI/wiki/Endpoints#endpoint-schedule) without a key. The example polls every five minutes. This is a project default, not a guaranteed service quota. Keep use personal, noncommercial and non-bulk under [MLBAM's data terms](https://gdx.mlb.com/components/copyright.txt). The endpoint can change.

### NFL scoreboard

The example uses the unofficial [ESPN team schedule](https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/9/schedule) for Green Bay (9). No key is required. Each team uses one request per refresh. The endpoint and season coverage may change. Use the provider's own team IDs when switching providers.

![Synthetic Packers schedule](tests/golden/nfl.png)

For the alternative provider, set `provider: balldontlie` and replace the ESPN IDs with [BALLDONTLIE IDs](https://nfl.balldontlie.io/#get-all-teams). Store your [API key](https://app.balldontlie.io/) outside YAML and version control.

For the installed service, use `sudoedit /etc/framedeck/framedeck.env` to add a line of the form `BALLDONTLIE_API_KEY=your-key`. Keep the file root-owned with mode 0600. Restart the service after updating the environment and configuration. Without the key, this adapter makes no request and reports MissingNFLKey in the journal. Cached games remain available with a stale indicator after a failed refresh.

The adapter batches favorites from eight days ago through sixteen days ahead, including preseason and playoffs. It displays the provider's game status, local kickoff or final result. Scores are periodic snapshots and may be delayed. See [provider terms](https://www.balldontlie.io/terms).

## Optional cryptocurrency watchlist

The watchlist is off by default. Set `plugins.crypto.enabled` to `true` in your copy of the [example YAML](config/framedeck.example.yaml). The example puts the watchlist after standings and before the clocks for 15 seconds. No additional packages are needed.

For an older configuration, merge these entries into the existing `plugins` and `slides` sections. Keep the other entries in place.

```yaml
plugins:
  crypto:
    enabled: true
    provider: coingecko
    currency: usd
    assets:
      bitcoin: BTC
      ethereum: ETH
      solana: SOL
      dogecoin: DOGE
slides:
  - {id: crypto.watchlist, enabled: true, duration_seconds: 15, refresh_seconds: 300}
```

For the installed service, edit `/etc/framedeck/config.yaml` and run `sudo systemctl restart framedeck` after saving. Setting either the plugin or the slide to `enabled: false` stops requests and removes the watchlist from rotation.

### Try the offline demo

```sh
mkdir -p exports
sed '/^  crypto:$/,+1s/enabled: false/enabled: true/' config/framedeck.example.yaml > exports/crypto-demo.yaml
PYTHONPATH=src python3 -m framedeck --demo -c exports/crypto-demo.yaml --export exports/crypto
```

Open **exports/crypto/index.html**. The [synthetic fixture](src/framedeck/fixtures/crypto.json) includes USD and EUR prices for Bitcoin, Ethereum, Solana and Dogecoin, plus a USD example for Wrapped Bitcoin. Other pairs show Price unavailable in demo mode.

![Synthetic cryptocurrency prices](tests/golden/crypto.png)

### Card layout

Cards resize automatically in YAML order. One asset fills the slide, two sit side by side, three put the first asset above a pair, and four form a 2×2 grid. Remove an entry under `plugins.crypto.assets` to enlarge the remaining cards. A missing quote keeps its place. Each card shows the local update time for today or the date for older quotes.

### Configure prices

Choose one to four [CoinGecko IDs](https://docs.coingecko.com/reference/coins-list) in display order under assets. The value beside each ID is its display ticker. Use a single [supported currency](https://docs.coingecko.com/reference/simple-supported-currencies) such as usd or eur. Changing currency selects a separate cache. A dash means the provider supplied no 24-hour change. Zero is shown explicitly. Times are local to the dashboard. Missing, older or failed updates keep the last good quote marked Stale. Quotes more than 15 minutes old also show Stale.

Run without `--demo` for network data. FrameDeck batches the watchlist into one [Simple Price](https://docs.coingecko.com/reference/simple-price) request every 300 seconds by default. That is up to 8,928 scheduled calls in 31 days before retries and restarts. Check [CoinGecko limits and attribution](https://www.coingecko.com/en/api/pricing) before shortening the interval. FrameDeck credits CoinGecko on the slide and links to it in the gallery.

The adapter uses public access by default. To use a [CoinGecko Demo API key](https://docs.coingecko.com/demo/reference/authentication), set `COINGECKO_DEMO_API_KEY` in your environment or in `/etc/framedeck/framedeck.env` for the installed service. Keep this file root-owned with mode 0600 and restart the service. Keep keys out of YAML and version control. FrameDeck's offline `--demo` flag never contacts CoinGecko, even when a key is set.

## Optional stock watchlist

Enable `plugins.stocks.enabled` in the [example](config/framedeck.example.yaml) and restart FrameDeck. For an existing installation, merge these entries into the current sections. Place the slide after crypto and before the clocks to match the example.

```yaml
plugins:
  stocks:
    enabled: true
    provider: yahoo_chart
    symbols: ["AAPL:NASDAQ", "NVDA:NASDAQ", "^DJI", "^GSPC"]
slides:
  - {id: stocks.watchlist, enabled: true, duration_seconds: 15, refresh_seconds: 900}
```

The cards resize to fit one to four symbols in list order. Apple and Nvidia show prices in USD. The [Dow Jones Industrial Average](https://finance.yahoo.com/quote/%5EDJI/) and [S&P 500](https://finance.yahoo.com/quote/%5EGSPC/) show index levels in points. DAY compares each value to its previous close. A dash means the reference close is missing or zero.

Each card shows the local quote time or an older quote's date. Open and Closed describe the regular session. Prices may be delayed even during trading. A known delay displays Delayed. Failed, invalid or older updates retain the previous value marked Stale. Without a previous value the card displays Price unavailable. Disable either the plugin or slide to stop fetching.

### Preview the watchlist

To preview stocks without credentials or a Pi, run these commands from the project root with the dependencies above.

```sh
mkdir -p exports
sed '/^  stocks:$/,+1s/enabled: false/enabled: true/' config/framedeck.example.yaml > exports/stocks-demo.yaml
PYTHONPATH=src python3 -m framedeck --demo -c exports/stocks-demo.yaml --export exports/stocks
```

Open **exports/stocks/index.html**. Demo mode uses [synthetic quotes](src/framedeck/fixtures/stocks.json). Other symbols have no demo data.

![Stock watchlist with synthetic prices](tests/golden/stocks.png)

### Yahoo Finance charts

The optional `yahoo_chart` adapter uses an unofficial endpoint without credentials. It accepts US symbols qualified with `:NASDAQ` or `:NYSE` and the two index identifiers above. It requests one daily chart per symbol every 15 minutes by default and estimates the session from the regular trading window. Coverage, availability and delays can change. Check [Yahoo's terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) before enabling automated access, caching or display. Use the file provider for data you supply yourself.

### Local JSON without an API key

Set `provider: file` and set `file` to an absolute path readable by the dashboard account, for example /var/lib/framedeck/quotes.json. Supply your own permitted data. FrameDeck reads up to 64 KiB per refresh. A separate process can update the file by atomic replacement. Here is one synthetic entry.

```json
{
  "AAPL:NASDAQ": {
    "price": 218.42,
    "currency": "USD",
    "as_of": "2026-12-18T19:59:00Z",
    "previous_close": 215.68,
    "session": "open",
    "delayed": true
  }
}
```

Price, three-letter currency and an ISO timestamp with a timezone are required. Session accepts open, closed or unknown. Missing or zero prior close produces a dash. Percentages compare against the instrument's own previous close, without currency conversion.

### Twelve Data

Use `provider: twelve_data` with one to four exchange-qualified listings such as `AAPL:NASDAQ`. Remove the two Yahoo index IDs before switching. Review [plan coverage and display permissions](https://twelvedata.com/pricing) and allow for [per-symbol credit use](https://support.twelvedata.com/en/articles/5203360-batch-api-requests) even in a batch.

Set `TWELVE_DATA_API_KEY` outside YAML. For a foreground Bash session, use `read -rsp 'Quote API key> ' TWELVE_DATA_API_KEY` followed by `export TWELVE_DATA_API_KEY`. For systemd, set `TWELVE_DATA_API_KEY=your-key` in /etc/framedeck/framedeck.env, owned by root with mode 0600. Restart the service. Without a key the adapter makes no request.

## Configure live data

Copy [the example](config/framedeck.example.yaml) to config/framedeck.yaml. Replace the coordinates, location, timezone and placeholder contact in user_agent. Use a writable cache_dir such as ~/.cache/framedeck for a desktop user. Remove --demo and specify the private file for live data. Live PNG export waits for one fetch per source. The rotating dashboard refreshes in the background.

- Version 1 supports the legacy theme and a fixed 480×320 canvas. Use display.backend **framebuffer** or **preview**. CLI preview and export override the device setting.
- The ordered slides list enables views. For the original four weather pages, keep only the four `weather.*` entries in `slides`. Copy legacy slide_seconds to each duration_seconds. Move framebuffer to display.device. Keep the original legacy/config.json private and unmodified.
- Positive integer duration_seconds sets time on screen. refresh_seconds controls data sampling even while hidden. Shared weather sources use the shortest requested interval. Clock refreshes align to wall time, so use 60 for minute precision. Set world_zones to one through four IANA zone names.
- Weather alerts default to always visible. Use visible_when: active_alerts to show only unexpired alerts. Remove interrupt for strict rotation. Fresh matching events can interrupt once per revision per session. Stale reports never interrupt. This is a periodic information display and should not be relied on for emergency warnings.
- NWS needs a contact user agent and a supported US location. The default providers require no API keys. Keep optional credentials in a restricted environment file outside the repository. Exported images and HTML can contain personal information.
- CPU usage needs two samples. The first sample and missing temperature sensors show dashes. A live single-pass export has only one CPU sample.

## Run on the Pi

The target is a Pi 3 with a configured Waveshare 3.5A ILI9486 at /dev/fb1. FrameDeck reads stride and offsets from the driver. No desktop or display server is needed. Stop the legacy dashboard and any other framebuffer writers first. Run as a user with video group access.

```sh
PYTHONPATH=src python3 -m framedeck -c config/framedeck.example.yaml --demo
```

Press Ctrl+C to stop. Test again with your private configuration and without --demo. Check colors, orientation, slide changes and offline recovery before enabling boot startup.

### Install the systemd service

Install the [Debian dependencies](#try-the-demo), [prepare your private configuration](#configure-live-data) and set `cache_dir: /var/cache/framedeck` before running these commands from the project root. These commands install only the new package and service. The config copy is for first installation.

```sh
id framedeck || sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin framedeck
sudo install -d /opt/framedeck/src /etc/framedeck
sudo cp -R src/framedeck /opt/framedeck/src/
sudo install -m 0640 -o root -g framedeck config/framedeck.yaml /etc/framedeck/config.yaml
sudo install -m 0644 deploy/framedeck.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now framedeck
journalctl -u framedeck -n 50
```

The service supplies video group access, retries startup until /dev/fb1 exists and starts without waiting for networking. For a different device, change both display.device and ExecStartPre. Restart after configuration changes with `sudo systemctl restart framedeck`. To roll back, run `sudo systemctl disable --now framedeck` before restarting the previous dashboard.

## Development

Run `PYTHONPATH=src python3 -m unittest discover -s tests` from the root. See the [test plan](docs/testing.md), [architecture](ARCHITECTURE.md), [plugin guide](docs/plugins.md), [roadmap](ROADMAP.md) and [contributor notes](AGENTS.md). Pi acceptance is in progress. License selection remains open.
