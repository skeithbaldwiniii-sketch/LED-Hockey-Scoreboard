# Changelog

## Unreleased — December 2026 integration (proposed Release 3.0)

Reconciles Git baseline `9534f20` (Release 2E) and the production source exported from the Raspberry Pi's November 23, 2026 release.

### Added

- PWHL pregame team records and conference ranks; asynchronous standings refresh and last-success caching.
- League-specific LED colors for 12 PWHL teams and consistent Vegas alias handling.
- HockeyTech goal coordinate decoding and identity validation; live and morning coordinate enrichment with asynchronous incremental caching.
- PWHL final-game goal recovery after restart, shootout-aware ordinary goal validation, and asynchronous recovery retries.
- NHL Three Stars tracking for completed and disappeared games, bounded polling, complete-three-player validation, statistics layout including goalie save percentage, and first-frame diagnostics.
- Offline regression tests for combined controller modes, actual cache behavior with simulated feeds, a real background-worker race, shootout coverage, final-score checks, standings and Three Stars rendering.

### Preserved

- Release 2E schedule prevalidation, per-league fetch-status flags, cache rollback and preservation, morning scorer index protection, missing clock support, and fresh-LIVE-only goal alerts.
- Odds matching, refresh limits, exception-detail suppression, and malformed-market guards.
- Two-panel hardware mapping and NHL compact team-name layouts; existing README media and desktop simulator.

### Integration fixes

- Shared verified TLS bundle for Windows and Linux, including Odds API and new HockeyTech requests. Added conditional Windows `tzdata` dependency.
- Separate schedule cache from the postgame display projection; keep completed NHL tracker records out of the morning display.
- Guard final-game recovery against duplicate IDs and validate responses against the requested final score even if the game leaves the schedule before a response arrives.
- Updated four baseline controller test files for the intentionally changed PWHL pregame and NHL final display contracts; no baseline test cases removed.
- Keep controller CSV diagnostics in the ignored `diagnostics/` directory.

### Verification and limitations

- Original repository archive: 115 tests passed; December integrated source: 133 offline tests passed in the integration environment.
- The November installation was observed on the Pi; the December reconciliation has not been deployed to or tested on physical hardware.
- Live API and real-game verification of the combined version remains outstanding. Goal paths are approximations; shootout attempts are not animated. The PWHL regular-season ID is configured explicitly and must be updated for future seasons.

## Release 2E — October 2026

Repository baseline: `9534f20`. API batch validation, independent league cache rollback/recovery, nullable NHL game clock support, and LIVE-only new-goal alerts. Original Windows test suite: 115 passing cases.
