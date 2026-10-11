# NHL & PWHL LED Hockey Scoreboard

A Raspberry Pi-powered RGB LED hockey scoreboard that displays NHL and PWHL game information on a HUB75 RGB LED matrix.

The project uses Windows as the primary development and simulation environment, with a Raspberry Pi 4 driving the physical display in production.

## Features

- NHL and PWHL game schedules, scores, and game states
- Pregame, live, and final game displays
- Team-specific display colors and compact text for a 64×32 pixel panel
- Period and game-clock information
- NHL play-by-play goal detection and goal alerts
- Previous-day final scores and a morning-results display
- Scheduled display operation, including off/dark periods
- Shared data and rendering modules for development and the physical display
- Windows LED display simulator
- Raspberry Pi HUB75 hardware output
- Systemd service for automatic startup and application restart
- NHL pregame odds provider and compact renderer in the codebase; production integration not yet verified

## Hardware

Current production hardware:

- Raspberry Pi 4 Model B (4 GB)
- Waveshare RGB-Matrix-P5-64x32 panel
- 64×32 RGB pixels
- HUB75 interface
- 5V / 4A external power supply

The panel is driven from the Raspberry Pi GPIO using [`rpi-rgb-led-matrix`](https://github.com/hzeller/rpi-rgb-led-matrix). The current panel configuration uses the FM6127 driver.

## Software Architecture

```text
NHL API ──────┐
              │
PWHL API ─────┤
              ▼
          led_data.py
              │
              ▼
     scoreboard_renderer.py
              │
        ┌─────┴─────┐
        ▼           ▼
 led_simulator.py  led_hockey.py
   (Windows)          (Pi)
                       │
                       ▼
                    led_pi.py
                       │
                       ▼
                  HUB75 Panel
```

The data layer and renderer are shared between development and production. Hardware-specific output is handled by the Raspberry Pi display backend.

## NHL Odds Integration

The codebase includes an NHL odds provider and a compact odds renderer designed for the 64×32 display.

- Odds events are matched to NHL games using team identity and scheduled start time.
- Odds are eligible only for matching NHL pregame games.
- Other leagues and unmatched games are excluded.
- The provider reads `ODDS_API_KEY` from the process environment first, then falls back to a local `.env` file.
- Refresh checkpoints use the `America/New_York` timezone.
- Refreshes are skipped when there are no eligible NHL pregame games.
- If a refresh fails, existing odds records are preserved rather than replaced with an empty result.

### Odds configuration

Create a local `.env` file:

```text
ODDS_API_KEY=your_api_key_here
```

Keep `.env` private. It should remain excluded by `.gitignore`. The `.env.example` file documents the required variable without containing a real key.

### Odds refresh checkpoints

| Day | Refresh checkpoints |
|---|---|
| Monday–Friday | 4:00 PM and 6:00 PM |
| Saturday–Sunday | 10:00 AM, 1:00 PM, 4:00 PM, and 6:00 PM |

These are the checkpoints defined by the current provider code. Verify production deployment separately before assuming the physical Pi is running the latest odds changes.

## Schedule Fetch Resilience

The data layer now includes status-returning schedule-fetch helpers:

- `get_nhl_games_with_status()` returns NHL games together with a success flag.
- `get_pwhl_games_with_status()` returns PWHL games together with a success flag.
- `merge_games_with_fetch_status()` replaces data for a league whose fetch succeeded while preserving cached games for a league whose fetch failed.
- `get_previous_day_final_games(return_status=True)` can report NHL and PWHL fetch status independently for morning-results data.

This distinction matters because a successful API response containing zero games is different from a failed request. A successful empty response can clear that league's cached schedule; a failed request should not be treated as an empty schedule.

In morning-results mode, an individual goal/play-by-play lookup failure is handled separately from the schedule request. A schedule can still be considered successfully fetched even if one game's goal details could not be retrieved.

**Integration status:** These fetch-status helpers and their tests have been implemented locally. The cache-preserving refresh logic is present in the `led_hockey_pi.py` development prototype. The production entry point is `led_hockey.py`; do not assume the prototype's refresh behavior is active on the Raspberry Pi unless it is deliberately integrated and deployed.

## Display Scheduling

The production Raspberry Pi scheduler selects the active display mode using the `America/New_York` timezone.

### Weekdays

| Time | Mode |
|---|---|
| 12:00 AM–12:59 AM | Live |
| 1:00 AM–5:59 AM | Off |
| 6:00 AM–6:59 AM | Morning results |
| 7:00 AM–3:59 PM | Off |
| 4:00 PM–11:59 PM | Live |

### Weekends

| Time | Mode |
|---|---|
| 12:00 AM–12:59 AM | Live |
| 1:00 AM–7:59 AM | Off |
| 8:00 AM–11:59 PM | Live |

## Development on Windows

Windows is the primary development and testing environment. The simulator allows layout and rendering changes to be checked without powering the physical LED panel.

Install project dependencies in your chosen Python environment:

```powershell
python -m pip install -r requirements.txt
```

Run the simulator:

```powershell
python .\led_simulator.py
```

### Compile and test

Compile the relevant Python modules:

```powershell
python -m py_compile .\led_data.py .\led_hockey.py .\led_pi.py .\scoreboard_renderer.py .\test_fetch_status.py
```

Run the focused fetch-status tests:

```powershell
python -m unittest -v .\test_fetch_status.py
```

Run test discovery:

```powershell
python -m unittest discover -v
```

The fetch-status regression tests cover failed requests versus successful empty schedules, per-league cache merging, legacy list-returning helpers, independent morning-results fetch status, and the case where a goal-detail lookup fails after a successful schedule fetch.

The focused fetch-status suite currently contains 12 tests. These tests have passed in the local development environment. They do not require the physical LED panel.

Additional odds-focused regression scripts can be run from PowerShell:

```powershell
python .\odds_start_time_matching_test.py
python .\odds_schedule_test.py
python .\odds_refresh_carousel_test.py
python .\odds_snapshot_refresh_test.py
```

The `real_windows_control_loop_test.py` integration script can make live NHL API requests. It is not a fully offline test.

**Hardware caution:** `led_hockey.py` and hardware-oriented prototypes may initialize the physical LED matrix. Do not run them casually on a Windows development machine or during production operation. Use the simulator for ordinary layout checks.

## Raspberry Pi Production Setup

The physical scoreboard runs on Raspberry Pi OS and uses [`rpi-rgb-led-matrix`](https://github.com/hzeller/rpi-rgb-led-matrix) to drive the HUB75 display. Install and configure its required system dependencies according to the library's documentation.

### Manual launch

From the project directory on the Raspberry Pi:

```bash
sudo .venv/bin/python led_hockey.py
```

### systemd service

Check the service:

```bash
sudo systemctl status hockey-scoreboard
```

Follow the live service log:

```bash
sudo journalctl -u hockey-scoreboard -f
```

Restart the service only when intentionally deploying or troubleshooting a production change:

```bash
sudo systemctl restart hockey-scoreboard
```

The service is configured to start at boot and to be managed by systemd. Test code changes locally before planning a Pi deployment.

## Current Project Status

The production system has a functioning Raspberry Pi 4 and HUB75 display and supports NHL/PWHL game information, scheduled modes, morning results, goal alerts, and the shared renderer/simulator workflow. The codebase also contains NHL odds-provider functionality.

The current Windows development branch integrates the dual-panel LED controller, NHL pregame odds, animated goal spotlights, morning scorer recaps, postgame Three Stars, and cache-preserving API error handling into the tracked production modules. The implementation has passed 81 offline regression tests, including controller lifecycle, scheduling, odds matching, goal animations, and simulated Raspberry Pi hardware-interface tests. Animated GIF demonstrations of the goal visualization and morning recap are included in this README. These updates have not yet been deployed to the running Raspberry Pi and require physical hardware verification before production release.

Before publishing a commit, review `git status` and the complete diff. Add only intended source, test, and documentation files; do not accidentally include local backups, experimental prototypes, credentials, or `.env` files.

## Roadmap

Potential future improvements include:

- Support for multiple chained LED panels
- Additional game statistics and display modes
- Expanded goal animations
- Team logos
- Live score ticker
- Shot heatmaps
- Puck-path visualization
- Broadcast-oriented display modes

---

## LED Display Demonstrations

The Hockey LED Scoreboard uses a Raspberry Pi to drive two chained 64x32 RGB LED matrix panels, creating a **128x32 pixel display**.

The dual-panel architecture separates game information from contextual visualizations.

- **Left Panel:** NHL/PWHL matchups, live scores, game clocks, goal notifications, and final results.
- **Right Panel:** Pregame NHL betting odds, rink visualizations, animated goal trajectories, and postgame information.

### Animated Goal Visualization

The scoreboard uses NHL play-by-play event coordinates to generate a simplified visual representation of a scoring play.

When a goal occurs, the right LED panel can display an animated puck trajectory from the recorded goal-event location toward the appropriate net, followed by a goal-location flash.

The left panel continues displaying game information throughout the animation.

![Hockey LED Scoreboard Goal Animation](docs/media/goal_animation.gif)

*Simulation generated using the production Python rendering modules with synthetic game data. The animation illustrates a shot-to-net trajectory rather than reconstructing every pass in the scoring play.*

### Morning Recap Demonstration

The scoreboard includes a morning results mode that rotates through completed games and their goal scorers.

Each scorer is displayed for approximately three seconds, while the second LED panel animates the corresponding shot-to-net trajectory when valid NHL event coordinates are available.

After the final scorer is displayed, the scoreboard advances to the next completed game.

![Hockey LED Scoreboard Morning Recap](docs/media/morning_recap.gif)

*Simulated 128x32 LED output using production rendering modules and synthetic game data. This demonstration includes two games, five goals, and a missing-coordinate fallback.*

### Additional Display Demonstrations

Additional demonstrations are planned for:

- Pregame matchups and live betting odds
- Live game transitions and score updates
- Morning recaps featuring completed games and goal scorers
- Three Stars of the Game presentations

These visualizations will be documented as their display behavior is validated.
