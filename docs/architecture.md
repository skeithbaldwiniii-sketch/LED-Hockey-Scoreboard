# Architecture and data flow

[Back to the project README](../README.md#software-architecture)

This document describes the reconciled **Release 3.0 RC1** source. It describes software behavior and interfaces, without using photographs or recordings of the physical installation. The diagrams are logical views, not exhaustive import graphs or measured timing traces.

## 1. Data reliability and fetch recovery

`led_data.py` returns two lists through `get_games_with_fetch_status(cached_games, mode)`. The merged list supports display continuity; the fresh list supports side effects. The same contract is used for current games and previous-day morning results.

```mermaid
flowchart TD
    START["Refresh due in active display mode"] --> FETCH["Fetch NHL and PWHL independently"]
    FETCH --> CHECK{"League response and batch valid?"}
    CHECK -->|No| FAIL["Keep prior league games<br/>Restore internal score and goal caches if processing failed"]
    CHECK -->|Yes| NORMAL["Normalize games and retrieve goal details"]
    NORMAL --> OK{"League processing succeeds?"}
    OK -->|No| FAIL
    OK -->|Yes| VALID["Publish successful league result<br/>Empty result can clear old games"]
    FAIL --> MERGE["merged_games<br/>Successful results plus failed-league cache"]
    VALID --> MERGE
    VALID --> FRESH["fresh_games<br/>Successful league results only"]
    MERGE --> CACHE["Validated schedule cache"]
    CACHE --> NEXT["Next refresh uses this cache"]
    CACHE --> CAROUSEL["Carousel projection<br/>Add retained NHL POSTGAME entries in LIVE mode"]
    FRESH --> GUARD{"Mode LIVE and game status LIVE?"}
    GUARD -->|Yes| GOAL["Compare known goal IDs<br/>New-goal detection"]
    GUARD -->|No| SKIP["No new-goal alert"]
    FRESH --> FINALS["Observe NHL finals in LIVE mode"]
    FINALS --> CAROUSEL
```

The decision and normalization branches apply **per league**, not to the combined response. A successful NHL request can update the display even when the PWHL request fails, and vice versa. Failed morning goal-detail lookups can leave a successful final schedule without scorer details; they do not automatically fail the schedule batch. A normalization failure restores the league's pre-processing score and goal cache snapshots.

The controller's `schedule_games` list is the input to subsequent status-aware refreshes. Its `games` list is a separate display projection that may contain retained NHL `POSTGAME` entries. The distinction prevents presentation-only state from becoming schedule cache state. The first observed goal ID is remembered without announcing it as a new goal. Displaying a known latest-goal card is distinct from detecting a new goal.

### Refresh and enrichment responsibilities

| Component | Execution and eligibility | Recovery behavior |
| --- | --- | --- |
| [`led_data.py`](../led_data.py) | Controller refresh, nominal 10-second interval in active modes | Validate league batches; restore internal caches on normalization failure; preserve failed-league schedule data |
| [`odds_provider.py`](../odds_provider.py) | Controller refresh at configured Eastern-time checkpoints; only eligible NHL pregame games | Retain the previous snapshot on failed refresh; suppress potentially credential-bearing exception details; match identity and start time |
| [`pwhl_standings_cache.py`](../pwhl_standings_cache.py) + [`pwhl_standings.py`](../pwhl_standings.py) | One controller-managed background worker; eligible PWHL pregame games in LIVE mode | Last successful snapshot; approximately 30-minute success interval and five-minute failure retry |
| [`pwhl_game_coordinate_cache.py`](../pwhl_game_coordinate_cache.py) + [`pwhl_goal_coordinates.py`](../pwhl_goal_coordinates.py) | Two background workers; goal enrichment in LIVE and MORNING_RESULTS | Match goal ID, period, time and team; retain partial matches; retry missing data; handle new goals arriving during a pending request |
| [`pwhl_final_goal_cache.py`](../pwhl_final_goal_cache.py) + [`pwhl_postgame_goals.py`](../pwhl_postgame_goals.py) | One background worker; final PWHL games in LIVE mode | Reject duplicate or incomplete goal lists; validate against the requested final score if the game rotates away; allow one awarded shootout goal when shootout events are reported |
| [`three_stars_tracker.py`](../three_stars_tracker.py) | Bounded synchronous polling during LIVE data refreshes; at most two due games per refresh, roughly 60 seconds per game | Keep completed NHL entries in the carousel; wait up to one hour; acknowledge first ready frame after the draw returns |

The PWHL coordinate and final caches default to a five-minute retry interval. Their `tick()` methods collect completed futures and submit eligible work without waiting for unfinished HTTP requests. The standings snapshot is refreshed by a controller-managed executor. These intervals are scheduling targets, not response-time guarantees: synchronous schedule, odds and NHL postgame requests can delay the controller loop.

All these HTTP paths use the verified certificate configuration in [`http_config.py`](../http_config.py), including the controller's direct NHL landing lookup. `REQUESTS_CA_BUNDLE` or `CURL_CA_BUNDLE` can override the default Linux system bundle or certifi fallback. The odds key comes from the environment or a local ignored `.env`; no private keys are needed for the offline test suite.

## 2. Display routing and goal presentation

The scheduler selects the operating mode in `America/New_York`. The controller then selects a game and chooses the left and right frame independently. The following flow is evaluated repeatedly; it is not a linear progression that every game must follow. `POSTGAME` is a retained NHL presentation state, not an additional league API status.

```mermaid
flowchart TD
    MODE{"Scheduler mode"}
    MODE -->|OFF| OFF["Clear display<br/>Expire retained NHL postgame entries on entry"]
    MODE -->|MORNING_RESULTS or LIVE| HAS{"Games available?"}
    HAS -->|No| EMPTY["No games / idle rink"]
    HAS -->|Yes| SELECT["Select current game in carousel"]
    SELECT --> MORNING{"Morning recap?"}
    MORNING -->|Yes| RECAP["Final score and current scorer<br/>Animate matching goal if coordinates exist"]
    MORNING -->|No| STATUS{"Selected game status"}
    STATUS -->|PREGAME| LEAGUE{"League"}
    LEAGUE -->|NHL| ODDS["Matchup / odds or unavailable frame"]
    LEAGUE -->|PWHL| STAND["Matchup / standings"]
    STATUS -->|POSTGAME| READY{"Three Stars ready?"}
    READY -->|Yes| STARS["Final score / Three Stars"]
    READY -->|No| PENDING["Final score / idle rink"]
    STATUS -->|LIVE or FINAL| ENRICH["Game score<br/>Recover PWHL final goal if available<br/>Enrich PWHL goal coordinates"]
    ENRICH --> GOAL{"Latest goal available?"}
    GOAL -->|No| RINK["Game score / idle rink"]
    GOAL -->|Yes| CARD["Goal card / estimated puck travel / goal card<br/>Skip travel if coordinates are unusable"]
    EMPTY --> DRAW["Draw left and right 64 x 32 frames"]
    RECAP --> DRAW
    ODDS --> DRAW
    STAND --> DRAW
    STARS --> DRAW
    PENDING --> DRAW
    RINK --> DRAW
    CARD --> DRAW
```

The main LIVE carousel uses an eight-second interval; morning scorer rotation targets three seconds per scorer. The spotlight starts with a 2.5-second goal-card phase, then uses a 1.4-second animation phase and returns to the goal card. If coordinates are unavailable, the card remains useful even though there is no puck travel. A PWHL spotlight can restart when delayed coordinates arrive. Morning animations use the selected scorer's goal rather than the latest goal; a goal flash can be held for the remainder of that scorer's interval. Rotation and refreshes can interrupt a presentation. Goal paths are estimated straight lines from event coordinates to an inferred net, not full puck tracking. Shootout attempts are not animated.

## 3. Rendering and verification boundaries

| Module or interface | Role |
| --- | --- |
| [`scoreboard_renderer.py`](../scoreboard_renderer.py) | Game frames, final scores, scorer cards and NHL Three Stars; shared team colors |
| [`led_rink_renderer.py`](../led_rink_renderer.py) | Rink and approximate puck-travel frames |
| [`odds_renderer.py`](../odds_renderer.py) | NHL pregame odds and unavailable fallback |
| [`pwhl_standings_renderer.py`](../pwhl_standings_renderer.py) | PWHL records and conference rank when available |
| [`led_pi.py`](../led_pi.py) | Combines two 64×32 frames at x offsets 0 and 64; swaps the matrix canvas on vertical sync |
| [`led_simulator.py`](../led_simulator.py) | Separate single-panel Tkinter simulator; shares data and game renderers but does not execute the full production controller |

Offline regression tests exercise data contracts, cache behavior, mode transitions, goal presentation and mocked LED driver boundaries. [`conftest.py`](../conftest.py) blocks unmocked Requests HTTP calls and redirects Three Stars diagnostics to temporary test directories. The recorded RC1 suite result is **133 passing tests on Windows and Linux**. Synthetic README media illustrates renderer output without asserting live-game or on-device performance.

The November production installation and December reconciled source are separate versions until the latter is deployed. Live NHL/PWHL API verification and physical dual-panel validation of RC1 remain pending. No deployment is implied by these diagrams.
