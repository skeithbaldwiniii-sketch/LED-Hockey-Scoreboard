# NHL & PWHL LED Hockey Scoreboard

A Python-powered hockey scoreboard for **two chained 64×32 HUB75 RGB LED panels**, forming a **128×32 display** driven by a Raspberry Pi 4. The project combines NHL and PWHL game information with contextual visuals such as NHL pregame odds, goal-path animations, and postgame presentations.

Development, automated testing, and pixel-accurate previews are performed on Windows. The Raspberry Pi runs the physical display.

> **December integration candidate (proposed Release 3.0):** Combines the tested Release 2E repository baseline (`9534f20`) with the PWHL and NHL postgame features installed on the physical Pi on November 23, 2026. The reconciled source passes **133 offline tests** in the integration environment. It has not yet been deployed to the Pi; publishing repository code does not update or restart the service.

## LED Display Demonstrations

Each LED panel has a distinct role:

| Left panel (64×32) | Right panel (64×32) |
| --- | --- |
| Matchups, scores, game clock, final results, and scorer information | NHL pregame odds, PWHL pregame records, rink visualization, goal animation, or NHL postgame Three Stars |

### Goal animation

![Dual-panel LED goal animation](docs/media/goal_animation.gif)

The right panel shows a simplified puck trajectory from recorded NHL or PWHL goal-event coordinates toward an inferred net. The left panel continues showing game information. The live controller includes an initial goal card, a **1.4-second** puck animation, and a final goal card. The available coordinates describe a shot location, not tracked puck movement.

*Simulated output from the production Python rendering modules using synthetic game data. This represents a shot-to-net path, not a reconstruction of the full passing sequence.*

### Morning recap

![Dual-panel LED morning recap](docs/media/morning_recap.gif)

Morning-results mode rotates through completed games and their scorers. Each scorer is displayed for approximately **three seconds**, with a corresponding shot-to-net animation when usable goal coordinates are available. If coordinates are unavailable, the right panel shows the rink without an invented puck path.

*Simulated output from the production renderers using two fictional games, five scorer presentations, and a missing-coordinate example. The GIF's playback is illustrative rather than a capture of the Pi service.*

### NHL pregame odds

![NHL pregame matchup and odds](docs/media/nhl_pregame_odds.png)

The right panel displays the moneyline, shared puck-line spread and over/under total for an NHL pregame matchup. Prices are colored by team; the displayed odds are fictional examples, not current market prices.

### PWHL pregame standings

![PWHL matchup with team records and conference ranks](docs/media/pwhl_pregame_standings.png)

The right panel displays each team's W–L–OTL record and conference rank (`R2`, `R5`) when available. The left panel shows the matchup and scheduled start time.

### PWHL live goal spotlight

![PWHL goal card and animated shot-to-net path](docs/media/pwhl_goal_spotlight.gif)

The right panel presents the scorer, assists, period and clock, animates the estimated shot-to-net path, then returns to the goal card. The left panel continues to show the game score and clock.

### NHL postgame Three Stars

![NHL final score and Three Stars](docs/media/nhl_three_stars.png)

The final score remains visible while the right panel presents the three ranked players, with skater goals and assists or a goalie's single-game save percentage.

*The new demonstrations use the actual Release 3.0 RC1 rendering functions, fictional game data, and nearest-neighbor scaling of the logical 128×32 display. They are not recordings of physical hardware, live games or API requests.*

<details>
<summary>Additional display states and recovery behavior</summary>

#### PWHL live scoreboard

![PWHL live score, clock and idle rink](docs/media/pwhl_live_score.png)

#### PWHL latest-goal card

![PWHL scorer, assists and goal time](docs/media/pwhl_latest_goal.png)

#### PWHL completed-game goal recovery

![PWHL final score with a recovered goal spotlight](docs/media/pwhl_final_goal_recovery.gif)

This illustrative sequence shows the idle rink before recovered goal metadata is available, followed by the goal card and animation. The simulated wait is not a measured API recovery time.

#### NHL odds unavailable

![NHL pregame matchup with unavailable odds fallback](docs/media/nhl_odds_unavailable.png)

</details>

## Features

- NHL and PWHL schedules, game states, scores, team colors, periods, and clocks
- Pregame, live, final, and scheduled morning-results displays
- **Two-panel 128×32 output**, with separate game-information and contextual-visual panels
- NHL-only pregame moneyline, puck line, and totals, when valid matching odds are available
- Strict odds matching by teams, scheduled start time, league, and pregame status; unavailable-odds fallback
- NHL play-by-play goal detection, scorer spotlights, and animated shot-to-net paths
- Morning scorer rotation and previous-day final results
- PWHL pregame team records (W–L–OTL) and conference rankings, with cached standings
- League-specific PWHL colors for 12 teams, including the `VEG`/`VGS` alias
- PWHL goal-coordinate enrichment for live and morning displays; completed-game goal recovery after restart
- Shootout-aware final-game validation, with no invented trajectories for missing coordinates
- NHL postgame Three Stars with bounded polling, complete-list validation, player statistics, and timing diagnostics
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
- GPIO ribbon connection to the first HUB75 panel; a HUB75 chain ribbon connects the panels
- Two dedicated 5 V panel power supplies (one per panel), plus a separate Raspberry Pi power supply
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

`PiLEDDisplay.draw_dual_frame()` maps the left frame to **x=0–63** and the right frame to **x=64–127**. Mock-driver regression tests validate both panel boundaries, dimensions, clearing, and out-of-bounds pixel handling. The November Pi installation has been observed running normally on the physical panels. The reconciled December source still requires its own on-device deployment and validation.

### Hardware wiring overview

The physical signal chain enters the right-hand panel first and continues to the left-hand panel. Each panel has its own 5 V supply; the Raspberry Pi is independently powered.

```mermaid
flowchart RL
    PI["Raspberry Pi 4"] -->|GPIO ribbon| RIGHT["Right panel<br/>64 x 32 HUB75<br/>First in chain"]
    RIGHT -->|HUB75 OUT to IN| LEFT["Left panel<br/>64 x 32 HUB75<br/>Second in chain"]
    PR["5 V supply A"] -->|5 V and return| RIGHT
    PL["5 V supply B"] -->|5 V and return| LEFT
    PP["Pi power supply"] --> PI
```

The signal connections require a common ground reference. The separate positive supply outputs are not intended to be paralleled. This is a conceptual wiring diagram, not a GPIO pinout or an electrically verified schematic.

See [Hardware wiring and power arrangement](docs/hardware.md) for the signal chain, grounding requirements and display-coordinate relationship.

## Software Architecture

The scoreboard separates API ingestion, display scheduling, cached enrichment, pixel rendering, and hardware output. The diagram describes the tracked Release 3.0 RC1 source, not a verified deployment of that release to the Pi.

```mermaid
flowchart TD
    NHL["NHL API"] --> DATA["Game data<br/>led_data.py"]
    PWHL["PWHL / HockeyTech"] --> DATA
    NHL --> STARS["Three Stars tracker<br/>bounded polling"]
    PWHL --> WORK["PWHL background workers<br/>standings, coordinates, final goals"]
    ODDSAPI["Odds API"] --> ODDS["Odds snapshot<br/>odds_provider.py"]
    DATA -->|Merged and fresh games| CTRL["Controller<br/>led_hockey.py"]
    STARS -->|Postgame records| CTRL
    WORK -->|Cached enrichment| CTRL
    ODDS -->|Matched markets| CTRL
    SCHED["scheduler.py<br/>OFF / MORNING_RESULTS / LIVE"] --> CTRL
    CTRL --> LEFT["Game and scorer renderer<br/>64 x 32 left frame"]
    CTRL --> RIGHT["Odds, standings, stars,<br/>goal card or rink<br/>64 x 32 right frame"]
    LEFT --> DRIVER["PiLEDDisplay.draw_dual_frame"]
    RIGHT --> DRIVER
    DRIVER --> PANEL["128 x 32 HUB75 display"]
```

- **Data integrity:** the status-aware fetch contract keeps validated schedule data separate from fresh-data side effects and the NHL postgame display projection. A failed league refresh retains that league's cached games.
- **Concurrency:** PWHL standings and goal-enrichment requests use background workers. Schedule retrieval, odds refreshes and bounded Three Stars polling run in the controller's data-refresh path.
- **Transport:** HTTP clients share `http_config.py` for verified HTTPS on Windows and Linux; odds credentials remain outside the tracked source.
- **Rendering:** `scoreboard_renderer.py`, `led_rink_renderer.py`, `odds_renderer.py` and `pwhl_standings_renderer.py` produce pixel buffers independently of the physical matrix driver.
- **Development:** `led_simulator.py` is a separate single-panel Tkinter preview using shared data and rendering helpers. Offline tests and the README media generator exercise the tracked renderers without the Pi driver. They are not a full hardware simulation.

See [Architecture and data flow](docs/architecture.md) for the detailed fetch-recovery diagram, worker policies, display routing diagram, and verification boundaries.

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

## PWHL Pregame, Goal Animations, and NHL Postgame

| Component | Responsibility |
| --- | --- |
| `pwhl_standings.py` | HockeyTech conference standings; season ID `11` for the 2026–27 regular season |
| `pwhl_standings_cache.py` | Last successful snapshot, approximately 30-minute refresh and five-minute failure retry |
| `pwhl_standings_renderer.py` | W–L–OTL records, team colors, and conference rank when space permits; rank hidden before a team plays |
| `pwhl_goal_coordinates.py` | Decode JSON/JSONP, transform the HockeyTech location canvas, and match goals by ID, period, time, and team |
| `pwhl_game_coordinate_cache.py` | Background coordinate fetches, incremental goal updates, and pending-request race handling |
| `pwhl_postgame_goals.py` | Recover scorer/assists, chronological latest goal, and shootout-event metadata |
| `pwhl_final_goal_cache.py` | Background final recovery, unique-goal coverage checks, and retry throttling |
| `three_stars_tracker.py` | Monitor completed NHL games, poll for all three stars, retain postgame entries, and record first displayed frame |
| `http_config.py` | Use a configured CA bundle, the Linux system CA bundle where available, or certifi; certificate verification stays enabled |

PWHL standings display total wins (including non-regulation wins), regulation losses, and overtime/shootout losses. Rankings are conference rankings, not league-wide rankings. The season ID must be reviewed when the season changes.

Live and morning PWHL goals are enriched only with matching reported coordinates. The animation uses a straight-line shot-to-net approximation; it is not puck-tracking data. If usable coordinates are missing, the scorer information can still be shown. Final PWHL games recover ordinary goals, including those in shootout-decided games; shootout attempts themselves are not animated. The final cache allows one awarded shootout goal in the scoreboard total when the feed explicitly reports shootout events.

Completed NHL games transition to a retained postgame display. Pending Three Stars data leaves the right panel on the rink; the complete three-player list is shown once available. The tracker polls up to two pending games per data refresh, approximately once per minute per game, and stops after its one-hour wait limit. The controller records a first-frame acknowledgment after drawing the ready presentation. The generated `diagnostics/three_stars_controller.csv` is ignored by Git.

## Release 2E — Reliability and Validation

Release 2E consists of **13 commits** on top of the earlier documented GitHub release, culminating in **`dac4e32`**. Its focus is defensive API processing and stable display behavior rather than changes to the physical panel layout.

- **Input integrity:** Validate NHL/PWHL game identities, states, and scores; reject malformed or unsupported game records.
- **Batch-first processing:** Check all relevant schedule entries before starting goal-detail lookups, for both normal refreshes and previous-day morning results.
- **Failure isolation:** Preserve cached games and restore internal score/goal caches when a league batch fails. A malformed NHL batch does not automatically discard successful PWHL data, or vice versa.
- **Graceful incomplete data:** Allow missing NHL live clock/period fields without substituting misleading values.
- **Goal-alert safeguards:** Restrict new-goal alerts to games explicitly classified as `LIVE`, and use successfully fetched games rather than retained stale entries for alert detection.
- **Maintainability:** Consolidate repeated PWHL game validation into one shared helper used by the builder and batch prevalidation.

**Verification:** The Windows development environment reports **115 passing automated tests**. These include focused malformed-batch, cache-rollback, status classification, production 64×32 frame, and controller goal-status guard tests. Goal-alert guard coverage checks the production condition in source; it is not a substitute for exercising the complete physical controller loop.

**Historical deployment boundary:** Release 2E was published to GitHub without deploying that exact revision. The November Pi source and Release 2E have now been compared and reconciled in the December integration candidate. The Pi does not yet run this combined version.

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

The current `requirements.txt` lists `requests`, `certifi`, and Windows-only `tzdata` for IANA timezone support. For the offline regression suite, install `pytest` separately if needed:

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

**Latest integration full-suite result: 133 tests passed** (`python -m pytest -q`, offline Linux integration environment, December 2026). The original Windows baseline had 115 passing tests. The combined suite updates the pregame and NHL FINAL expectations to the new layouts and adds 18 cases covering real cache and tracker logic with simulated feeds, controller lifecycles, standings, shootout coverage, a background-worker race, and renderer behavior. Coverage includes malformed NHL/PWHL batches, independent cache rollback and morning-results protection, nullable NHL clock/period values, production frame rendering, goal-alert status gating, mode transitions, odds matching and refresh behavior, goal spotlight phases, and a mocked `rgbmatrix` dual-panel backend. The full-suite count is a recorded result from the development workspace; the tracked-only command above excludes unrelated local files by design.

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
| Release 2E repository baseline | `9534f20`; 115 offline tests passed |
| November PWHL features | Installed on physical Pi; standings, morning animations, and general display operation observed |
| November live/final PWHL animation | Installed; controller simulations passed; real-game animation confirmation pending |
| NHL odds and Three Stars | Retained in the December integration; offline lifecycle tests passed |
| December combined candidate | 133 offline tests passed; publication and hardware deployment pending |
| Mocked 128×32 mapping | Passed |
| Existing animation GIFs | Preserved in `docs/media/` |

The current Pi release and the repository candidate are different implementations. This repository reconciliation preserves the Release 2E validation and odds-key protection while adding the November features. The candidate must be tested on Windows, reviewed, and deployed with a verified backup and rollback plan before it becomes the physical service's source of truth.

## Roadmap

- Review and publish the reconciled repository candidate; keep future production changes under version control.
- Confirm PWHL live and final animations against actual games, including inferred net direction and delayed data.
- Deploy the combined release with a verified backup, dependency and systemd checks, and rollback protection.
- Observe standings, Three Stars, and animation presentation; update documentation and media as needed.
- Review the PWHL standings season identifier when the next season begins.
- Explore richer goal paths, additional statistics, team logos, and optional live tickers only when supported by available data.

## Repository Hygiene

Never commit `.env`, API keys, odds runtime caches, local backups, or experimental applications unintentionally. Review `git status`, the intended file list, and the complete diff before pushing. Historical odds experiments and unrelated desktop tools are outside the production LED controller's tracked release scope.
