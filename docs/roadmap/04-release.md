# Service rollout and rollback

[Roadmap](../../ROADMAP.md) · v0.1 item 4 · acceptance in progress

Prepare a reproducible v0.1 installation after the Pi acceptance checks pass.

## Approach

Follow the README on a clean Trixie installation. Use a private config, one framebuffer writer and the dedicated service account. Keep the previous installation available. Review distribution rights and obtain the owner’s license choice.

## Acceptance checks

**Validation and deployment · 35ca190**

- [x] Validate the sample YAML and systemd unit. The Pi 3 ran Trixie with Python 3, Pillow 11.1.0, NumPy 2.2.4, Requests 2.32.3, PyYAML 6.0.2, DejaVu fonts and tzdata.
- [x] Install the service and reboot the Pi. FrameDeck started automatically with zero restarts and the legacy service disabled. The cache directory belonged to the service account with mode 0700. The journal showed initial retries and all four weather views recovered.

**Pi 3 upgrade · c6955c3**

- [x] Stop and start the service during upgrade. Installed files matched the revision and the service was enabled and running with zero automatic restarts.
- [ ] Cold boot this revision offline with a populated cache and again with an empty test cache. Reconnect after each boot and verify recovery.
- [ ] Disable FrameDeck before restoring the previous writer. Verify rollback and return to FrameDeck with only one writer active.

**Distribution**

- [ ] Verify the README installation on a clean Trixie system.
- [ ] Document remaining release limitations, obtain the license decision and verify the distribution archive excludes private files and includes the approved license.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Release only after the hardware results and license decision are recorded.
