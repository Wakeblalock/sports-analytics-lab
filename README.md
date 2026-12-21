# College Football Yardage Lab

A browser-based Streamlit prototype for college football team yardage projections.

## V0.8 features

- Optional live CollegeFootballData (CFBD) integration.
- Season selector and FBS team matchup selection.
- Passing and rushing offensive averages plus opponent yards allowed, calculated from CFBD game box scores.
- Recent five-game medians to reduce the effect of outlier performances.
- Initial opponent-strength normalization using the season averages of each team's opponents.
- Manual projected home-team margin and game-total inputs, with an adjustable game-script pass/rush mix heuristic.
- Side-by-side baseline and game-script-adjusted yardage projections.
- Pace and play-volume context: plays per game, recent five-game median plays, passing attempts, and rushing attempts when available from CFBD.
- Play-volume metrics are displayed as context only; they do not yet modify yardage projections.
- Selected-matchup schedule context from CFBD: kickoff converted to Central Time, week, venue, and neutral-site status.
- Game-script adjustment redistributes projected yards between passing and rushing while preserving each team's combined yardage.
- Editable model inputs, national benchmarks, matchup projections, and charts.
- Sample-data fallback when live data is disabled or unavailable.

## Streamlit deployment

1. Deploy this repository from Streamlit Community Cloud using branch `main` and main file `app.py`.
2. Open the app's **Manage app → Settings → Secrets**.
3. Add your CFBD key in TOML format:

   ```toml
   CFBD_API_KEY = "your_actual_api_key"
   ```

4. Save the secret and reboot the app if it does not restart automatically.

Never put API keys in source files, commits, screenshots, or public repository settings.

## Run locally

Python 3.10+:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `.streamlit/secrets.toml` containing the same `CFBD_API_KEY` entry, then run:

```bash
streamlit run app.py
```

## Projection method

For each team and yardage category:

`Projected Yards = (Team Offensive Average × Opponent Defensive Average Allowed) / National Benchmark`

Passing and rushing are projected separately and summed for total projected offensive yards.

## Data and model limitations

- Live inputs are derived from team box-score statistics returned by CFBD's `GET /games/teams` endpoint for the selected season and FBS classification.
- The app computes per-game averages from games returned by the API. Teams with no returned game records are not listed.
- National benchmarks remain editable prototype defaults (225 passing yards/game and 150 rushing yards/game); they are not automatically calculated from the live season yet.
- Opponent-strength normalization is an initial schedule adjustment based on opponents' season offensive and defensive yardage averages; it is not a full opponent-adjusted efficiency or play-by-play model.
- Game-script adjustments are a transparent heuristic: the expected trailing team receives a passing-volume nudge and the expected leading team receives a rushing-volume nudge. The adjustment preserves combined projected yardage. Sensitivity is capped and adjustable; this is not yet calibrated against play-by-play data.
- A future model-validation phase is planned for historical projection accuracy and consistency ratings. It will require saved pregame predictions, actual game results, and documented treatment of injuries and other availability information; those ratings are not implemented yet.
- The manually entered game total is used to display an implied score and does not independently change yardage.
- Pace-based yardage adjustments, automatic sportsbook-line retrieval, injuries, and weather are not yet included. CFBD's dedicated weather endpoint may require a higher API plan.
- Sample team values are fictional and used only when live mode is turned off or unavailable.

## Files

- `app.py` — Streamlit interface.
- `cfbd_api.py` — CFBD API client and team-stat aggregation.
- `calculations.py` — projection functions.
- `sample_data.py` — illustrative fallback data.
- `requirements.txt` — dependencies.
