# College Football Yardage Lab

A browser-based Streamlit prototype for college football team yardage projections.

## V0.9 features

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
- Historical prediction log: save a pregame snapshot of both teams' projected passing, rushing, and total yards, plus model settings and matchup context.
- Manual postgame entry for actual passing and rushing yards, with optional notes.
- CSV export and import/merge so the user can keep a portable historical record between app sessions.
- Game-script adjustment redistributes projected yards between passing and rushing while preserving each team's combined yardage.
- Editable model inputs, national benchmarks, matchup projections, and charts.
- Sample-data fallback when live data is disabled or unavailable.

## Historical prediction records

The first history release uses Streamlit session state as a temporary working copy and CSV export/import as the durable backup. Streamlit Community Cloud's local filesystem and in-memory session state must not be treated as permanent storage. Download `yardage_lab_prediction_history.csv` after adding predictions or results, and upload that file when returning to restore/merge records. Records are matched by a unique prediction ID during import. Actual game statistics are entered manually in this version; automated results ingestion and accuracy grading are future work.

## Provider-independent data architecture

The Streamlit dashboard imports football data through `data_provider.py`, not directly from a vendor client. This interface is responsible for selecting an adapter and returning normalized team and schedule records. The current adapter delegates to `cfbd_api.py`.

- `data_provider.py` — stable application-facing provider interface and normalized data contract.
- `cfbd_api.py` — current CollegeFootballData-specific implementation.
- `app.py` — consumes the provider interface; it should not need vendor-specific changes when another compatible adapter is added.

To configure the current provider, the optional Streamlit secret is:

```toml
FOOTBALL_DATA_PROVIDER = "cfbd"
```

If omitted, `cfbd` is the default. A future provider can be added as another adapter in `data_provider.py` (or a separate provider module) by mapping its fields into the same normalized schema. Switching providers may still require mapping differences in team IDs, stat definitions, historical coverage, and authentication. The interface reduces coupling; it does not guarantee every provider offers identical data.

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
- Historical pregame predictions and manually entered actual passing/rushing results can now be saved and exported in V0.9. Accuracy metrics, consistency ratings, and the Choking Hazard / Late Night Fisting indices are not implemented yet; they require a sufficiently large, validated historical sample.
- The manually entered game total is used to display an implied score and does not independently change yardage.
- Pace-based yardage adjustments, automatic sportsbook-line retrieval, injuries, and weather are not yet included. CFBD's dedicated weather endpoint may require a higher API plan.
- Sample team values are fictional and used only when live mode is turned off or unavailable.

## Files

- `app.py` — Streamlit interface.
- `history_store.py` — portable history schema, CSV import/export, and merge helpers.
- `data_provider.py` — provider-independent data interface.
- `cfbd_api.py` — CFBD API client and team-stat aggregation.
- `calculations.py` — projection functions.
- `sample_data.py` — illustrative fallback data.
- `requirements.txt` — dependencies.
