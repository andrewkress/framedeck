# Working on FrameDeck

- Treat legacy/ as read-only, including its private configuration. Never stage local configuration, credentials, caches or personal observations. Use synthetic fixtures and stage specific files.
- The initial architecture review is approved. Keep changes within the current ROADMAP.md phase.
- Follow docs/plugins.md. Keep network and blocking work outside scheduling, and device access inside the sole display writer. Preserve last-good snapshots across failures.
- Keep headless operation and Pi 3 memory limits in mind. Justify new dependencies. Keep GUI imports optional.
- For design changes, parse the YAML example with yaml.safe_load, check links and compare the example with the contract. For implementation changes follow docs/testing.md. Report hardware checks separately from simulated results.
- Update the example, contract and tests together when changing plugin behavior. Require explicit review for weather image differences.
