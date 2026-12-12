"""Generate README previews from actual scoreboard renderers, without HTTP or hardware.
Run from the repository using Python with Pillow and the runtime requirements installed.
All game data and statistics below are fictional; no live odds or results are used.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from scoreboard_renderer import render_game, render_final, render_goal_spotlight, render_three_stars
from odds_renderer import render_odds, render_odds_unavailable
from pwhl_standings_renderer import render_pwhl_standings
from led_rink_renderer import LEDRinkRenderer
from led_hockey import build_goal_animation_path

OUT = ROOT / 'docs' / 'media'
SCALE = 8
rink = LEDRinkRenderer()


def dual(left, right):
    assert len(left) == len(right) == 32
    assert all(len(row) == 64 for row in left + right)
    im = Image.new('RGB', (128, 32))
    im.putdata([pixel for l, r in zip(left, right) for pixel in l + r])
    return im.resize((128 * SCALE, 32 * SCALE), Image.Resampling.NEAREST)


def png(name, left, right):
    dual(left, right).save(OUT / name, optimize=True)


def gif(name, frames, durations):
    frames[0].save(OUT / name, save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=2, optimize=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    nhl = dict(league='NHL', away='PHI', home='BOS', status='PREGAME', start_time='7:00 PM')
    odds = dict(ml={'PHI': {'price': 145}, 'BOS': {'price': -165}},
                pl=dict(away_point=1.5, home_point=-1.5, away_price=-175, home_price=150),
                total=dict(line=5.5, over_price=-110, under_price=-110))
    png('nhl_pregame_odds.png', render_game(nhl), render_odds(nhl, odds))
    png('nhl_odds_unavailable.png', render_game(nhl), render_odds_unavailable())
    pwhl = dict(league='PWHL', away='MIN', home='VGS', status='PREGAME', start_time='8:00 PM')
    standings = {'MIN': dict(regulation_wins=5, non_reg_wins=2, losses=2, non_reg_losses=1, games_played=10, rank=2),
                 'VGS': dict(regulation_wins=3, non_reg_wins=1, losses=5, non_reg_losses=1, games_played=10, rank=5)}
    png('pwhl_pregame_standings.png', render_game(pwhl), render_pwhl_standings(pwhl, standings))
    live = dict(pwhl, status='LIVE', away_score=2, home_score=1, period=3, clock='08:42')
    png('pwhl_live_score.png', render_game(live), rink.render())
    goal = dict(goal_id=1, team='MIN', scorer='Alex Morgan', assists=['Jamie Lee', 'Taylor Reed'], period=3, time='08:42', x=39, y=-23)
    card = render_goal_spotlight(live, goal)
    png('pwhl_latest_goal.png', render_game(live), card)
    final_nhl = dict(nhl, status='FINAL', away_score=2, home_score=3)
    stars = [dict(name={'default': 'J. Miller'}, teamAbbrev='BOS', position='C', goals=2, assists=1),
             dict(name={'default': 'A. Carter'}, teamAbbrev='PHI', position='G', saves=36, shotsAgainst=39),
             dict(name={'default': 'R. Brooks'}, teamAbbrev='BOS', position='D', assists=2)]
    png('nhl_three_stars.png', render_final(final_nhl), render_three_stars(stars))
    path = build_goal_animation_path(goal)
    assert path
    left = render_game(live)
    # Illustrate one spotlight cycle, using the controller's 2.5 s initial card
    # and 1.4 s trajectory. Final-card hold is chosen for the README loop.
    frames = [dual(left, card)] + [dual(left, rink.render(path=path, progress=i/14)) for i in range(14)] + [dual(left, card)]
    gif('pwhl_goal_spotlight.gif', frames, [2500] + [100]*14 + [2500])
    # Final recovery: idle rink before recovered goal metadata arrives, followed
    # by the same spotlight sequence. Initial idle delay is illustrative only.
    final = dict(live, status='FINAL')
    left = render_final(final)
    card = render_goal_spotlight(final, goal)
    frames = [dual(left, rink.render()), dual(left, card)] + [dual(left, rink.render(path=path, progress=i/14)) for i in range(14)] + [dual(left, card)]
    gif('pwhl_final_goal_recovery.gif', frames, [1500, 2500]+[100]*14+[2500])
    print('Generated six PNG previews and two GIF demonstrations in', OUT)


if __name__ == '__main__':
    main()
