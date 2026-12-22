# FrameDeck v0.1

FrameDeck defaults to seven 480×320 slides on a Linux RGB565 framebuffer. The weather plugin uses the National Weather Service for current conditions, six hourly periods, daily highs and lows, and local alerts. The clock shows local time and up to four world cities. The system monitor samples CPU, memory, disk, temperature and uptime. Optional NFL and MLB scoreboards can run independently or together.

## Try the demo

From the project root on Raspberry Pi OS Trixie or Debian, install the headless dependencies and generate a preview.

```sh
sudo apt install python3-pil python3-numpy python3-requests python3-yaml fonts-dejavu-core tzdata
PYTHONPATH=src python3 -m framedeck -c config/framedeck.example.yaml --demo --export exports
```

Open **exports/index.html** in a browser. It cycles through seven snapshots at the configured durations. Use the arrow keys or buttons to skip ahead. The page embeds the PNGs and works offline. Re-export to refresh its contents. Each PNG is also saved separately. Export includes hidden slides for inspection and overwrites matching files.

For a running desktop window, install python3-tk and python3-pil.imagetk and use **--preview** in place of **--export exports**. Escape closes the window. The GUI is optional. On other systems with Python 3.11+ and Tk available, install with `python3 -m pip install .` in a virtual environment and use `framedeck` instead of `PYTHONPATH=src python3 -m framedeck`.

Demo uses a fixed Chicago weather fixture, synthetic system metrics and a clock starting at 2 PM Central on December 18, 2026. It never calls NWS or writes live caches.

## Switch features on or off

Use the [example YAML](config/framedeck.example.yaml) as a template. Set `enabled: false` under any plugin to turn off all its slides. To keep the local clock and hide world clocks, leave the clock plugin on and set `enabled: false` only on the `clock.world` slide. Omitted switches default to true. Keep at least one slide active. Restart FrameDeck after editing the configuration.

Disabled slides are excluded from rotation and new exports. Their settings are still validated. A source shared with another active slide can still refresh. For example, current weather uses hourly data even when the hourly screen is off. Disabling the whole weather plugin stops all NWS requests.

### NFL scoreboard

Enable `plugins.nfl.enabled` in a copy of the example. Leave `plugins.sports.enabled` off for NFL alone or enable both leagues. If upgrading an older configuration, copy the entire nfl block under plugins and the nfl.scores entry under slides. The slide has its own enable switch, duration and refresh interval. The example polls every five minutes.

The offline demo uses synthetic Ravens (6), Chiefs (14) and Eagles (18) games. Preview both scoreboards without credentials from the project root.

```sh
mkdir -p exports
sed -e '/^  sports:$/,+1s/enabled: false/enabled: true/' -e '/^  nfl:$/,+1s/enabled: false/enabled: true/' config/framedeck.example.yaml > exports/nfl-demo.yaml
PYTHONPATH=src python3 -m framedeck --demo -c exports/nfl-demo.yaml --export exports/nfl
```

Open **exports/nfl/index.html**. Demo data covers only fixture teams.

![Synthetic NFL scoreboard](tests/golden/nfl.png)

Live NFL uses the [BALLDONTLIE NFL Games API](https://nfl.balldontlie.io/#get-all-games). Its free tier includes games. [Create a key](https://app.balldontlie.io/) and choose one to three distinct [team IDs](https://nfl.balldontlie.io/#get-all-teams). Keep the key outside YAML and version control. For a foreground run in Bash, enter it at the hidden prompt.

```sh
read -rsp 'NFL API key> ' BALLDONTLIE_API_KEY
echo
export BALLDONTLIE_API_KEY
```

For the installed service, use `sudoedit /etc/framedeck/framedeck.env` to add a line of the form `BALLDONTLIE_API_KEY=your-key`. Keep the file root-owned with mode 0600. Restart the service after updating the environment and configuration. Without the key, live NFL makes no request and reports MissingNFLKey in the journal. Cached games remain available with a stale indicator after a failed refresh.

The adapter batches favorites from eight days ago through sixteen days ahead, including preseason and playoffs. It displays the provider's game status, local kickoff or final result. Scores are periodic snapshots and may be delayed. See [provider terms](https://www.balldontlie.io/terms).

### MLB scoreboard

Set `plugins.sports.enabled` to true in a copy of the example. For older configs, copy both the sports block and the sports.scores slide into the corresponding sections. To preview without changing your installation, run these commands from the repository root.

```sh
mkdir -p exports
sed '/^  sports:$/,+1s/enabled: false/enabled: true/' config/framedeck.example.yaml > exports/sports-demo.yaml
PYTHONPATH=src python3 -m framedeck -c exports/sports-demo.yaml --demo --export exports/sports
```

Open **exports/sports/index.html**. The sample uses synthetic games for the Cubs (112), White Sox (145) and Cardinals (138). Set team_ids to one through three distinct [MLB team IDs](https://statsapi.mlb.com/api/v1/teams?sportId=1) for live use. Demo data covers only the teams in its fixture.

![Synthetic MLB scoreboard](tests/golden/sports.png)

Each card lists visitors first and home team second. A shared matchup appears once. The adapter requests yesterday through three days ahead in one call. It prefers live games, then today's upcoming games, today's results, future matchups and finally recent results. Start times use the configured zone. An empty window is normal in the offseason. The update time is the last successful fetch, not a pitch timestamp.

The replaceable adapter uses the [MLB schedule endpoint](https://github.com/toddrob99/MLB-StatsAPI/wiki/Endpoints#endpoint-schedule) without a key. The example polls every five minutes. This is a project default, not a guaranteed service quota. Keep use personal, noncommercial and non-bulk under [MLBAM's data terms](https://gdx.mlb.com/components/copyright.txt). The endpoint can change.

## Configure live data

Copy [the example](config/framedeck.example.yaml) to config/framedeck.yaml. Replace the coordinates, location, timezone and placeholder contact in user_agent. Use a writable cache_dir such as ~/.cache/framedeck for a desktop user. Remove --demo and specify the private file for live data. Live PNG export waits for one fetch per source. The rotating dashboard refreshes in the background.

- Version 1 supports the legacy theme and a fixed 480×320 canvas. Use display.backend **framebuffer** or **preview**. CLI preview and export override the device setting.
- The ordered slides list enables views. Disable clock, sports, nfl and system for the original four pages. Copy legacy slide_seconds to each duration_seconds. Move framebuffer to display.device. Keep the original legacy/config.json private and unmodified.
- Positive integer duration_seconds sets time on screen. refresh_seconds controls data sampling even while hidden. Shared weather sources use the shortest requested interval. Clock refreshes align to wall time, so use 60 for minute precision. Set world_zones to one through four IANA zone names.
- Weather alerts default to always visible. Use visible_when: active_alerts to show only unexpired alerts. Remove interrupt for strict rotation. Fresh matching events can interrupt once per revision per session. Stale reports never interrupt. This is a periodic information display and should not be relied on for emergency warnings.
- NWS needs a contact user agent and a supported US location. Only the live NFL provider needs a key. Keep credentials in a restricted environment file outside the repository. Exported images and HTML can contain personal information.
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
