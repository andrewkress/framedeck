# FrameDeck v0.1

FrameDeck defaults to seven 480×320 slides on a Linux RGB565 framebuffer. The weather plugin uses the National Weather Service for current conditions, six hourly periods, daily highs and lows, and local alerts. The clock shows local time and up to four world cities. The system monitor samples CPU, memory, disk, temperature and uptime. An optional eighth slide displays news headlines.

## Try the demo

From the project root on Raspberry Pi OS Trixie or Debian, install the headless dependencies and generate a preview.

```sh
sudo apt install python3-pil python3-numpy python3-requests python3-yaml fonts-dejavu-core tzdata
PYTHONPATH=src python3 -m framedeck -c config/framedeck.example.yaml --demo --export exports
```

Open **exports/index.html** in a browser. It cycles through seven snapshots at the configured durations. Use the arrow keys or buttons to skip ahead. The page embeds the PNGs and works offline. Re-export to refresh its contents. Each PNG is also saved separately. Export includes hidden slides for inspection and overwrites matching files.

For a running desktop window, install python3-tk and python3-pil.imagetk and use **--preview** in place of **--export exports**. Escape closes the window. The GUI is optional. On other systems with Python 3.11+ and Tk available, install with `python3 -m pip install .` in a virtual environment and use `framedeck` instead of `PYTHONPATH=src python3 -m framedeck`.

Demo uses a fixed Chicago weather fixture, synthetic system metrics and a clock starting at 2 PM Central on December 18, 2026. It never calls NWS or writes live caches.

## Optional news headlines

Set `plugins.news.enabled` to true in a private copy of the [example configuration](config/framedeck.example.yaml). For an older configuration, copy both the news block under plugins and the news.headlines entry under slides. Restart FrameDeck to apply changes. The example uses a [NASA feed](https://www.nasa.gov/rss-feeds/) with no API key.

Every plugin, slide and news feed has an independent boolean enabled switch. Omitting it means true. Disabled entries still undergo validation. Turning off news or its slide stops all feed requests. To pause one feed, set enabled to false on that feed and keep another active. To pause all feeds, turn off the plugin. Keep at least one slide enabled.

### Preview with synthetic data

```sh
mkdir -p exports
sed '/^  news:$/,+1s/enabled: false/enabled: true/' config/framedeck.example.yaml > exports/news-demo.yaml
PYTHONPATH=src python3 -m framedeck --demo -c exports/news-demo.yaml --export exports/news
```

Open **exports/news/index.html**. Demo mode uses fictional sources and headlines and makes no feed requests.

![Sample news headlines](tests/golden/news.png)

### Choose your feeds

Use one to eight distinct, direct HTTPS URLs for RSS 2.0 or Atom feeds. The label appears above each headline. Choose public feeds you trust and follow each publisher's terms, attribution and polling guidance. Redirects are disabled, so enter the final feed URL. FrameDeck downloads only the feed, never linked articles, images or enclosures.

The example displays news for 15 seconds and checks each feed every 900 seconds. The three newest distinct headlines appear with their source and age. Healthy feeds get priority over cached fallback rows. If a feed fails, its last successful headlines can fill remaining space and carry a Cached label. Each feed has its own cache and retry schedule. Set max_age_hours to a positive whole number to change the 72-hour cutoff. Undated entries appear after dated entries and expire relative to when first seen.

## Configure live data

Copy [the example](config/framedeck.example.yaml) to config/framedeck.yaml. Replace the coordinates, location, timezone and placeholder contact in user_agent. Use a writable cache_dir such as ~/.cache/framedeck for a desktop user. Remove --demo and specify the private file for live data. Live PNG export waits for one fetch per source. The rotating dashboard refreshes in the background.

- Version 1 supports the legacy theme and a fixed 480×320 canvas. Use display.backend **framebuffer** or **preview**. CLI preview and export override the device setting.
- The ordered slides list enables views. Disable clock, system and news for the original four pages. Copy legacy slide_seconds to each duration_seconds. Move framebuffer to display.device. Keep the original legacy/config.json private and unmodified.
- Positive integer duration_seconds sets time on screen. refresh_seconds controls data sampling even while hidden. Shared weather sources use the shortest requested interval. Clock refreshes align to wall time, so use 60 for minute precision. Set world_zones to one through four IANA zone names.
- Weather alerts default to always visible. Use visible_when: active_alerts to show only unexpired alerts. Remove interrupt for strict rotation. Fresh matching events can interrupt once per revision per session. Stale reports never interrupt. This is a periodic information display and should not be relied on for emergency warnings.
- NWS needs a contact user agent and a supported US location. No key is needed for these plugins. Keep future credentials in a restricted environment file outside the repository. Exported images and HTML can contain personal information.
- CPU usage needs two samples. The first sample and missing temperature sensors show dashes. A live single-pass export has only one CPU sample.

## Run on the Pi

The target is a Pi 3 with a configured Waveshare 3.5A ILI9486 at /dev/fb1. FrameDeck reads stride and offsets from the driver. No desktop or display server is needed. Stop the legacy dashboard and any other framebuffer writers first. Run as a user with video group access.

```sh
PYTHONPATH=src python3 -m framedeck -c config/framedeck.example.yaml --demo
```

Press Ctrl+C to stop. Test again with your private configuration and without --demo. Check colors, orientation, slide changes and offline recovery before enabling boot startup.

### Install the systemd service

After installing the Debian dependencies above, run from the project root. These commands install only the new package and service. The config copy is for first installation.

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

Use /var/cache/framedeck for the service cache. The service supplies video group access, retries startup until /dev/fb1 exists and starts without waiting for networking. For a different device, change both display.device and ExecStartPre. Restart after configuration changes with `sudo systemctl restart framedeck`. To roll back, run `sudo systemctl disable --now framedeck` before restarting the previous dashboard.

## Development

Run `PYTHONPATH=src python3 -m unittest discover -s tests` from the root. See the [test plan](docs/testing.md), [architecture](ARCHITECTURE.md), [plugin guide](docs/plugins.md), [roadmap](ROADMAP.md) and [contributor notes](AGENTS.md). The physical Pi acceptance checks and license selection are pending.
