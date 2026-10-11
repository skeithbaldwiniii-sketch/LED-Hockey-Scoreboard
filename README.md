# NHL & PWHL LED Hockey Scoreboard

A Python-powered hockey scoreboard for **two chained 64×32 HUB75 RGB LED panels**, forming a **128×32 display** driven by a Raspberry Pi 4. The project combines NHL and PWHL game information with contextual visuals such as NHL pregame odds, goal-path animations, and postgame presentations.

Development, automated testing, and pixel-accurate previews are performed on Windows. The Raspberry Pi runs the physical display.

> **Deployment status:** The integrated dual-panel implementation on GitHub has passed **81 offline regression tests** and produced the demonstrations below. The updated code has **not yet been verified on the physical Raspberry Pi**. Publishing to GitHub does not deploy or restart the Pi service.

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
NHL API -----------+                  Odds provider / snapshot
                   |                          |
PWHL API ----------+                          |
                   v                          v
               led_data.py              odds_provider.py
                   |                          |
                   v                          v
          scoreboard_renderer.py        odds_renderer.py
                   |                          |
                   +----------+---------------+
                              |
                    led_hockey.py
                    (mode selection,
                    game carousel,
                    goal spotlight)
                              |
                 +------------+------------+
                 |                         |
         64x32 game frame          64x32 contextual frame
                                (odds, rink, Three Stars)
                 |                         |
                 +------------+------------+
                              |
                        led_pi.py
                   draw_dual_frame()
                              |
                     128x32 HUB75 chain
```

Key modules include `led_data.py` (API data and fetch status), `scheduler.py` (display modes), `scoreboard_renderer.py` (game and scorer frames), `led_rink_renderer.py` (rink and puck trajectory), `odds_provider.py` / `odds_renderer.py` (pregame odds), `led_hockey.py` (controller), and `led_pi.py` (physical display interface). The Windows simulator can be used for layout work without launching the Pi controller.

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

This cache-preserving flow has been integrated into the **tracked `led_hockey.py` controller** and covered by offline regression tests; it is no longer dependent on an older `led_hockey_pi.py` prototype.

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

To run only the tracked regression test files from **PowerShell**:

```powershell
python -m pytest -q (git ls-files "test_*.py")
```

**Latest recorded result: 81 tests passed.** The suite covers schedule failures and cache preservation, mode transitions, NHL-only odds guards, odds refresh behavior, morning rotation, goal spotlight phases and interruptions, FINAL transitions, and a mocked `rgbmatrix` dual-panel backend.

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
| Automated regression suite | **81 passed** (latest recorded run) |
| Mocked 128×32 pixel mapping | Passed |
| Goal animation GIF | Included in `docs/media/` |
| Morning recap GIF | Included in `docs/media/` |
| Integrated controller, odds, and renderer updates | Published to GitHub `main` through commit `6ba4de0` |
| Updated code deployed and verified on the physical Pi | **Pending** |

The Raspberry Pi has an existing running scoreboard installation, but it has **not yet been compared against or upgraded to the latest GitHub version**. In particular, do not assume that the live Pi is displaying the new odds, goal spotlight, morning animation, or Three Stars implementation until the deployment is verified.

## Roadmap

- Compare the installed Raspberry Pi code against the GitHub release and deploy with backups and rollback protection.
- Validate two-panel wiring, panel order, refresh behavior, and visual readability on actual LED hardware.
- Observe the newer Three Stars and postgame presentations before deciding on layout changes.
- Explore richer goal paths, additional statistics, team logos, and optional live tickers or broadcast-style display modes.
- Consider further geographic or shot-location visualizations only where the available hockey data supports them.

## Repository Hygiene

Never commit `.env`, API keys, odds runtime caches, local backups, or experimental applications unintentionally. Review `git status`, the intended file list, and the complete diff before pushing. Historical odds experiments and unrelated desktop tools are outside the production LED controller's tracked release scope.
