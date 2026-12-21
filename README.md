# FrameDeck v0.1

FrameDeck rotates seven 480×320 slides on a Linux RGB565 framebuffer. The weather plugin uses the National Weather Service for current conditions, six hourly periods, daily highs and lows, and local alerts. The clock shows local time and up to four world cities. The system monitor samples CPU, memory, disk, temperature and uptime.

## Try the demo

From the project root on Raspberry Pi OS Trixie or Debian, install the headless dependencies and generate a preview.

```sh
sudo apt install python3-pil python3-numpy python3-requests python3-yaml fonts-dejavu-core tzdata
PYTHONPATH=src python3 -m framedeck -c config/framedeck.example.yaml --demo --export exports
```

Open **exports/index.html** in a browser. It cycles through seven snapshots at the configured durations. Use the arrow keys or buttons to skip ahead. The page embeds the PNGs and works offline. Re-export to refresh its contents. Each PNG is also saved separately. Export includes hidden slides for inspection and overwrites matching files.

For a running desktop window, install python3-tk and python3-pil.imagetk and use **--preview** in place of **--export exports**. Escape closes the window. The GUI is optional. On other systems with Python 3.11+ and Tk available, install with `python3 -m pip install .` in a virtual environment and use `framedeck` instead of `PYTHONPATH=src python3 -m framedeck`.

Demo uses a fixed Chicago weather fixture, synthetic system metrics and a clock starting at 2 PM Central on December 18, 2026. It never calls NWS or writes live caches.

## Configure live data

Copy [the example](config/framedeck.example.yaml) to config/framedeck.yaml. Replace the coordinates, location, timezone and placeholder contact in user_agent. Use a writable cache_dir such as ~/.cache/framedeck for a desktop user. Remove --demo and specify the private file for live data. Live PNG export waits for one fetch per source. The rotating dashboard refreshes in the background.

- Version 1 supports the legacy theme and a fixed 480×320 canvas. Use display.backend **framebuffer** or **preview**. CLI preview and export override the device setting.
- The ordered slides list enables views. Remove clock and system entries for the original four pages. Copy legacy slide_seconds to each duration_seconds. Move framebuffer to display.device. Keep the original legacy/config.json private and unmodified.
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
