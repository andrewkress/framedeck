# Service rollout and rollback

[Roadmap](../../ROADMAP.md) · v0.1 item 4 · acceptance pending

Prepare a reproducible v0.1 installation after the Pi acceptance checks pass.

## Approach

Follow the README on a clean Trixie installation. Use a private config, one framebuffer writer and the dedicated service account. Keep the previous installation available. Review distribution rights and obtain the owner’s license choice.

## Acceptance checks

- [ ] Validate the sample YAML and systemd unit. Verify a cold boot without network, reconnect, then check cache ownership and journal output.
- [ ] Stop and restart the service. Disable FrameDeck before restoring the previous writer and confirm rollback works.
- [ ] Record the tested revision, dependencies and known limitations. Check the release archive excludes private files and includes the approved license.

Use the [testing guide](../testing.md). Record the revision, environment and observed outcomes before checking off any result.

## Decision

Release only after the hardware results and license decision are recorded.
