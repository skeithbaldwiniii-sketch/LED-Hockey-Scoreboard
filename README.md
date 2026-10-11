# NHL & PWHL LED Hockey Scoreboard

A Python-powered hockey scoreboard for **two chained 64×32 HUB75 RGB LED panels**, forming a **128×32 display** driven by a Raspberry Pi 4. The project combines NHL and PWHL game information with contextual visuals such as NHL pregame odds, goal-path animations, and postgame presentations.

Development, automated testing, and pixel-accurate previews are performed on Windows. The Raspberry Pi runs the physical display.

> **Release 2E status (October 2026):** The dual-panel controller and reliability improvements are committed to GitHub `main` at **`dac4e32`**, with **115 passing automated tests** on Windows. This release has **not yet been deployed to or verified on the physical Raspberry Pi**. Publishing to GitHub does not update or restart the Pi service.

## LED Display Demonstrations

Each LED panel has a distinct role:

| Left panel (64×32) | Right panel (64×32) |
| --- | --- |
| Matchups, scores, game clock, final results, and scorer information | NHL pregame odds, rink visualization, goal animation, or postgame Three Stars |

### Goal animation

![Dual-panel LED goal animation](docs/media/goal_animation.gif)

The right panel shows a simplified puck trajectory from the recorded NHL goal-event coordinates toward the appropriate net, followed by a goal flash. The left panel continues showing game information. The live controller includes an initial goal card, a **1.4-second** puck animation, and a final goal card.

*Simulated output from the production Python rendering modules using synthetic game data. This represents a shot-to-net path, not a reconstruction of the full passing sequence.*

### Morning recap

![Dual-panel LED morning recap](docs/media/morning_recap.gif)

Morning-results mode rotates through completed games and their scorers. Each scorer is displayed for approximately **three seconds**, with a corresponding shot-to-net animation when usable goal coordinates are available. If coordinates are unavailable, the right panel shows the rink without an invented puck path.

*Simulated output from the production renderers using two fictional games, five scorer presentations, and a missing-coordinate example. The GIF's playback is illustrative rather than a capture of the Pi service.*

## Features

- NHL and PWHL schedules, game states, scores, team colors, periods, and clocks
- Pregame, live, final, and scheduled morning-results displays
- **Two-panel 128×32 output**, with separate game-information and contextual-visual panels
- NHL-only pregame moneyline, puck line, and totals, when valid matching odds are available
- Strict odds matching by teams, scheduled start time, league, and pregame status; unavailable-odds fallback
- NHL play-by-play goal detection, scorer spotlights, and animated shot-to-net paths
- Morning scorer rotation and previous-day final results
- NHL postgame Three Stars presentation
- Independent NHL/PWHL fetch-status handling and cache preservation on API failures
- Batch prevalidation for both leagues, including previous-day results, before goal-detail lookups
- Null-safe NHL clock and period handling and LIVE-only new-goal alert eligibility
- Timezone-aware scheduling and planned OFF periods
- Windows-based rendering previews, mocked hardware testing, and Raspberry Pi HUB75 output
- `systemd` management for the Raspberry Pi service

## Hardware and Display Configuration

The intended dual-panel setup uses:

- Raspberry Pi 4 Model B (4 GB)
- Two 64×32 HUB75 RGB LED panels (Waveshare P5 panel family)
- Appropriate HUB75 connection hardware and an adequately sized external 5 V power supply for the connected panels
- [`rpi-rgb-led-matrix`](https://github.com/hzeller/rpi-rgb-led-matrix) for LED output

The tracked `led_pi.py` backend configures the following settings:

| Parameter | Value |
| --- | --- |
| Rows / columns per panel | `32` / `64` |
| Chain length used by `led_hockey.py` | `2` |
| Total logical dimensions | `128×32` |
| Parallel chains | `1` |
| GPIO slowdown | `4` |
| Hardware mapping | `regular` |
| Panel type | `FM6127` |
| Hardware pulsing | Disabled |

`PiLEDDisplay.draw_dual_frame()` maps the left frame to **x=0–63** and the right frame to **x=64–127**. Mock-driver regression tests validate both panel boundaries, dimensions, clearing, and out-of-bounds pixel handling. Physical orientation, electrical behavior, and refresh quality still need on-device validation.

## Software Architecture

```text
 NHL schedule API       PWHL schedule API         NHL odds API
         |                      |                      |
         +----------+-----------+                      v
                    |                          odds_provider.py
                    v                                 |
                led_data.py                           |
           (batch validation,                         |
            fetch-status flags,                       |
            cache recovery)                           |
                    |                                 |
                    +----------------+----------------+
                                     |
                              led_hockey.py <---- scheduler.py
                              (production mode,
                               refresh/carousel,
                               live goal detection)
                                     |
                  +------------------+------------------+
                  |                  |                  |
       scoreboard_renderer.py  led_rink_renderer.py  odds_renderer.py
                  |                  |                  |
                  v                  +--------+---------+
            64x32 left                        |
            game frame                  64x32 right frame
                  |                  (rink, odds, spotlights)
                  +------------------+-------+
                                     |
                             PiLEDDisplay(chain=2)
                                   led_pi.py
                                     |
                              128x32 HUB75 chain
```

Key modules include `led_data.py` (API data, validation, and fetch status), `scheduler.py` (display modes), `scoreboard_renderer.py` (game, scorer, and Three Stars frames), `led_rink_renderer.py` (rink and puck trajectory), `odds_provider.py` / `odds_renderer.py` (pregame odds), `led_hockey.py` (production controller), and `led_pi.py` (physical display interface).

The controller obtains `merged_games` and `fresh_games` from `get_games_with_fetch_status()`. `merged_games` preserves cached games for a league whose fetch fails; `fresh_games` contains only successfully fetched data eligible for new-goal detection. Rendering modules produce 64×32 pixel buffers without requiring the physical matrix driver; `PiLEDDisplay.draw_dual_frame()` combines the left and right frames for the two-panel chain.

The Windows simulator can be used for layout work without launching the Pi controller.

## NHL Pregame Odds

Pregame NHL odds appear on the **right-hand panel** when the odds snapshot matches the game. The integration:

- Rejects non-NHL and non-pregame games.
- Requires matching home/away identities and a closely matching scheduled start time.
- Renders partial markets defensively rather than crashing on missing prices.
- Shows an **ODDS UNAVAILABLE** frame when no valid match exists.
- Preserves prior snapshot data when an API refresh fails.
- Skips odds requests when there are no eligible NHL pregame games.

The provider reads `ODDS_API_KEY` from the process environment, with a local `.env` fallback. A local configuration file can contain:

```dotenv
ODDS_API_KEY=your_api_key_here
```

**Do not commit real keys.** `.env` is ignored by Git; `.env.example` is the tracked template.

The configured refresh checkpoints use `America/New_York` time:

| Days | Checkpoints |
| --- | --- |
| Monday–Friday | 4:00 PM and 6:00 PM |
| Saturday–Sunday | 10:00 AM, 1:00 PM, 4:00 PM, and 6:00 PM |

These settings describe the tracked code, not a verified deployment of those settings on the Pi.

## Fetch Resilience

The data layer distinguishes a **successful empty schedule** from a **failed API request**. Relevant interfaces include:

- `get_nhl_games_with_status()`
- `get_pwhl_games_with_status()`
- `merge_games_with_fetch_status()`
- `get_previous_day_final_games(return_status=True)`

When a league's refresh fails, previously cached games for that league can remain on the display while successful updates from the other league are applied. A successful empty schedule can clear that league's stale games. Morning-results goal-detail lookup failures do not automatically invalidate an otherwise successful schedule request.

Release 2E expands this protection beyond network errors. NHL and PWHL game batches are prevalidated before normalization and goal-detail lookups, both during regular schedule refreshes and when building previous-day morning results. Invalid scores, missing required game identities, unsupported states, and malformed records fail the affected league's batch; its prior cache state is restored instead of publishing partial results. Valid updates from the other league can still be displayed.

Missing NHL live period or clock values remain `None` rather than being fabricated. The production renderer can generate a valid frame when this information is unavailable. In the controller, only games whose own normalized status is `LIVE` can trigger **new** goal alerts, even while the overall scoreboard is operating in LIVE mode. Morning-results goal-detail failures remain separate from schedule failures.

This cache-preserving flow is integrated into the **tracked `led_hockey.py` controller**; it is not dependent on the older `led_hockey_pi.py` development prototype. Existing legacy list-returning helpers remain for compatibility with other scripts and are not the physical controller's status-aware fetch path.

## Release 2E — Reliability and Validation

Release 2E consists of **13 commits** on top of the earlier documented GitHub release, culminating in **`dac4e32`**. Its focus is defensive API processing and stable display behavior rather than changes to the physical panel layout.

- **Input integrity:** Validate NHL/PWHL game identities, states, and scores; reject malformed or unsupported game records.
- **Batch-first processing:** Check all relevant schedule entries before starting goal-detail lookups, for both normal refreshes and previous-day morning results.
- **Failure isolation:** Preserve cached games and restore internal score/goal caches when a league batch fails. A malformed NHL batch does not automatically discard successful PWHL data, or vice versa.
- **Graceful incomplete data:** Allow missing NHL live clock/period fields without substituting misleading values.
- **Goal-alert safeguards:** Restrict new-goal alerts to games explicitly classified as `LIVE`, and use successfully fetched games rather than retained stale entries for alert detection.
- **Maintainability:** Consolidate repeated PWHL game validation into one shared helper used by the builder and batch prevalidation.

**Verification:** The Windows development environment reports **115 passing automated tests**. These include focused malformed-batch, cache-rollback, status classification, production 64×32 frame, and controller goal-status guard tests. Goal-alert guard coverage checks the production condition in source; it is not a substitute for exercising the complete physical controller loop.

**Deployment boundary:** Release 2E is pushed to GitHub `main`, but the existing Raspberry Pi installation has not yet been compared with, updated to, or tested against this commit. Odds, dual-panel animations, morning recap, Three Stars, and the release's new protections still require on-device observation or verification as appropriate.

## Display Schedule

Display modes are determined using `America/New_York`, including daylight saving time changes.

### Weekdays

| Time (ET) | Mode |
| --- | --- |
| 12:00–12:59 AM | LIVE |
| 1:00–5:59 AM | OFF |
| 6:00–6:59 AM | MORNING_RESULTS |
| 7:00 AM–3:59 PM | OFF |
| 4:00–11:59 PM | LIVE |

### Weekends

| Time (ET) | Mode |
| --- | --- |
| 12:00–12:59 AM | LIVE |
| 1:00–7:59 AM | OFF |
| 8:00 AM–11:59 PM | LIVE |

In LIVE mode, the normal game carousel uses an **eight-second** interval. In MORNING_RESULTS mode, scorer entries use a **three-second** interval; games without scorer entries use the normal carousel interval.

## Development and Testing on Windows

Install the shared runtime dependencies in an appropriate Python environment:

```powershell
python -m pip install -r requirements.txt
```

The current `requirements.txt` lists `requests` and `certifi`. For the offline regression suite, install `pytest` separately if needed:

```powershell
python -m pip install pytest
```

The renderer and GIF validation workflows also use Pillow (`PIL`), which is a **development/preview dependency**, not part of the Pi runtime requirements:

```powershell
python -m pip install pillow
```

For a Windows display preview, the repository also contains `led_simulator.py`:

```powershell
python .\led_simulator.py
```

Run the full pytest discovery suite in the development workspace:

```powershell
python -m pytest -q
```

To run only the tracked regression test files from **PowerShell** (excluding local untracked prototypes):

```powershell
python -m pytest -q (git ls-files "test_*.py")
```

**Latest recorded full-suite result: 115 tests passed** (`python -m pytest -q`, Windows, October 2026). Coverage includes malformed NHL/PWHL batches, independent cache rollback and morning-results protection, nullable NHL clock/period values, production frame rendering, goal-alert status gating, mode transitions, odds matching and refresh behavior, goal spotlight phases, and a mocked `rgbmatrix` dual-panel backend. The full-suite count is a recorded result from the development workspace; the tracked-only command above excludes unrelated local files by design.

Avoid relying on Bash-style `test_*.py` expansion in PowerShell; pytest may receive the wildcard literally. Unrestricted pytest discovery can also find unrelated, untracked local prototypes.

**Hardware caution:** Do **not** execute `led_hockey.py` on Windows to test a layout. Its `main()` initializes the real Raspberry Pi display driver. Use the simulator or hardware-free tests instead. Preview GIFs use synthetic data and do not contact NHL/odds APIs.

## Raspberry Pi Production Setup

The Raspberry Pi requires the [`rpi-rgb-led-matrix`](https://github.com/hzeller/rpi-rgb-led-matrix) Python bindings and the appropriate hardware configuration in addition to the shared Python dependencies. `rgbmatrix` is a Pi-specific module; it is intentionally not included as an ordinary Windows-compatible dependency in `requirements.txt`.

The installed application is managed by `hockey-scoreboard.service`. Read-only diagnostics on the Pi include:

```bash
systemctl is-active hockey-scoreboard.service
systemctl show hockey-scoreboard.service -p User -p ExecStart -p WorkingDirectory
sudo systemctl status hockey-scoreboard.service
sudo journalctl -u hockey-scoreboard.service -n 50 --no-pager
```

**Do not start a second controller instance while the service is active**, or restart the service as part of routine development. Before deploying the GitHub version, compare the installed Pi files with the repository, back up the known-working installation and service settings, preserve `.env`, confirm dependencies, and prepare a tested rollback procedure.

## Release Status

| Area | Status |
| --- | --- |
| Windows integration and rendering | Validated offline |
| Automated regression suite | **115 passed** (Windows full-suite run, October 2026) |
| Mocked 128×32 pixel mapping | Passed |
| Goal animation GIF | Included in `docs/media/` |
| Morning recap GIF | Included in `docs/media/` |
| Release 2E data-integrity and controller safeguards | Published to GitHub `main` at commit **`dac4e32`** (13 new commits) |
| Release 2E deployed and verified on the physical Pi | **Pending — existing Pi service is unchanged** |

The Raspberry Pi has an existing scoreboard installation, but its installed code and current service environment have **not yet been compared against or upgraded to Release 2E**. Do not assume that the live Pi is displaying the new odds, goal spotlight, morning animation, Three Stars, or Release 2E reliability behavior until deployment and physical verification are complete.

## Roadmap

- Compare the installed Raspberry Pi code against the GitHub release and deploy with backups and rollback protection.
- Validate two-panel wiring, panel order, refresh behavior, and visual readability on actual LED hardware.
- Observe the newer Three Stars and postgame presentations before deciding on layout changes.
- Verify production Python dependencies, the existing `hockey-scoreboard.service` configuration, and a rollback procedure before the first Release 2E restart.
- Explore richer goal paths, additional statistics, team logos, and optional live tickers or broadcast-style display modes.
- Consider further geographic or shot-location visualizations only where the available hockey data supports them.

## Repository Hygiene

Never commit `.env`, API keys, odds runtime caches, local backups, or experimental applications unintentionally. Review `git status`, the intended file list, and the complete diff before pushing. Historical odds experiments and unrelated desktop tools are outside the production LED controller's tracked release scope.
