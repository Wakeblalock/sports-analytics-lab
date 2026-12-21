from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from calculations import apply_game_script, project_yards
from data_provider import CFBDAPIError, get_schedule, get_team_data
from sample_data import NATIONAL_BENCHMARKS, TEAM_STATS, SAMPLE_MATCHUP

st.set_page_config(page_title="College Football Yardage Lab", page_icon="🏈", layout="wide")
st.title("🏈 College Football Yardage Lab")
st.caption("V0.8 · Live data · Pace, game context and yardage projections")

st.sidebar.header("Data source")
st.sidebar.caption("Provider interface: configured independently from the projection engine.")
season = st.sidebar.selectbox("Season", [2026, 2025, 2024], index=0)
use_live = st.sidebar.toggle("Use CollegeFootballData live data", value=True)
st.sidebar.caption("Live data requires CFBD_API_KEY in Streamlit App Settings → Secrets.")

team_data = None
data_error = None
if use_live:
    try:
        team_data = get_team_data(season)
        if not team_data:
            data_error = f"No team game statistics were returned for {season}."
    except CFBDAPIError as exc:
        data_error = str(exc)

if team_data:
    st.success(f"Connected to CollegeFootballData · {season} season · {len(team_data)} teams loaded")
    source_data = team_data
    team_names = sorted(source_data.keys())
    default_away = team_names.index("LSU") if "LSU" in team_names else 0
    default_home = team_names.index("Texas") if "Texas" in team_names else min(1, len(team_names)-1)
else:
    source_data = TEAM_STATS
    team_names = list(source_data)
    default_away = team_names.index(SAMPLE_MATCHUP["away"])
    default_home = team_names.index(SAMPLE_MATCHUP["home"])
    if use_live:
        st.warning(f"Live data is unavailable: {data_error or 'Unknown API response.'} Showing illustrative sample data instead.")
    else:
        st.info("Sample-data mode is enabled. These teams and figures are fictional examples.")

st.sidebar.header("Model settings")
st.sidebar.write("Edit the team inputs below. Projections update automatically.")
st.sidebar.subheader("National benchmarks")
benchmarks = {}
for stat, default in NATIONAL_BENCHMARKS.items():
    benchmarks[stat] = st.sidebar.number_input(
        f"{stat.title()} benchmark (yards/game)", min_value=1.0,
        max_value=1000.0, value=float(default), step=1.0, key=f"benchmark_{stat}"
    )

st.subheader("Matchup")
c1, c2 = st.columns(2)
with c1:
    away_name = st.selectbox("Away team", team_names, index=default_away)
with c2:
    home_options = [name for name in team_names if name != away_name]
    home_index = home_options.index(team_names[default_home]) if team_names[default_home] in home_options else 0
    home_name = st.selectbox("Home team", home_options, index=home_index)

if team_data:
    st.subheader("Game context")
    try:
        schedule = get_schedule(season)
        matching_games = [
            game for game in schedule
            if game.get("homeTeam") == home_name and game.get("awayTeam") == away_name
        ]
        if not matching_games:
            matching_games = [
                game for game in schedule
                if {game.get("homeTeam"), game.get("awayTeam")} == {home_name, away_name}
            ]
        if matching_games:
            game = sorted(
                matching_games,
                key=lambda item: item.get("startDate") or "9999",
            )[0]
            kickoff = game.get("startDate")
            kickoff_label = "Not yet scheduled"
            if kickoff:
                try:
                    parsed = datetime.fromisoformat(kickoff.replace("Z", "+00:00"))
                    kickoff_label = parsed.astimezone(ZoneInfo("America/Chicago")).strftime(
                        "%a, %b %-d · %-I:%M %p CT"
                    )
                except (ValueError, TypeError):
                    kickoff_label = str(kickoff)
            venue = game.get("venue") or "Venue not listed"
            week = game.get("week")
            context_cols = st.columns(3)
            context_cols[0].metric("Kickoff", kickoff_label)
            context_cols[1].metric("Week", str(week) if week is not None else "Not listed")
            context_cols[2].metric(
                "Site",
                "Neutral" if game.get("neutralSite") else "Home field",
            )
            st.caption(f"Venue: {venue} · Schedule information from CollegeFootballData. Kickoff displayed in Central Time.")
        else:
            st.info("No scheduled head-to-head game was found for these teams in the selected season.")
    except CFBDAPIError as exc:
        st.info(f"Schedule context is temporarily unavailable: {exc}")

st.subheader("Projection input window")
window_options = ["Full-season average", "Last 5 games · median"]
if team_data:
    window_options.append("Opponent-adjusted season average")
input_window = st.radio(
    "Use which team-performance sample?",
    window_options,
    horizontal=True,
    help="Opponent-adjusted values normalize season production and yards allowed for the average quality of opponents faced.",
)
st.subheader("Editable team statistics")
edit_cols = st.columns(2)
edited = {}
for col, team_name in zip(edit_cols, [away_name, home_name]):
    with col:
        st.markdown(f"**{team_name}**")
        original = source_data[team_name]
        edited[team_name] = {}
        use_recent = input_window == "Last 5 games · median" and "recent_off_pass" in original
        use_adjusted = input_window == "Opponent-adjusted season average" and "adjusted_off_pass" in original
        if use_recent:
            st.caption(f"Recent sample: {original.get('recent_games', 0)} games")
        elif use_adjusted:
            st.caption("Season averages normalized for opponent strength")
        for key, label in [
            ("off_pass", "Offense: passing yards/game"),
            ("off_rush", "Offense: rushing yards/game"),
            ("def_pass_allowed", "Defense: passing yards allowed/game"),
            ("def_rush_allowed", "Defense: rushing yards allowed/game"),
        ]:
            source_key = f"recent_{key}" if use_recent else (f"adjusted_{key}" if use_adjusted else key)
            edited[team_name][key] = st.number_input(
                label, min_value=0.0, max_value=1000.0,
                value=float(original[source_key]), step=1.0,
                key=f"{season}_{team_name}_{input_window}_{key}"
            )

if team_data:
    st.subheader("Pace and play volume")
    st.caption(
        "Play counts are reported separately from yardage projections in V0.7. "
        "Recent figures are the median across each team's latest five returned games. "
        "Pace does not yet change projected yards."
    )
    pace_rows = []
    for team_name in (away_name, home_name):
        values = source_data[team_name]
        plays = values.get("plays_for_per_game", 0.0)
        if plays > 0:
            pace_rows.append({
                "Team": team_name,
                "Plays/game": plays,
                "Last 5 plays · median": values.get("recent_plays_for_per_game", 0.0),
                "Pass attempts/game": values.get("pass_attempts_per_game", 0.0),
                "Rush attempts/game": values.get("rush_attempts_per_game", 0.0),
            })
    if pace_rows:
        st.dataframe(pd.DataFrame(pace_rows).round(1), use_container_width=True, hide_index=True)
    else:
        st.info(
            "Play-volume fields were not available in the returned CFBD game statistics "
            "for these teams. Yardage projections are unaffected."
        )

away = edited[away_name]
home = edited[home_name]
away_projection = project_yards(
    away["off_pass"], home["def_pass_allowed"], benchmarks["passing"],
    away["off_rush"], home["def_rush_allowed"], benchmarks["rushing"]
)
home_projection = project_yards(
    home["off_pass"], away["def_pass_allowed"], benchmarks["passing"],
    home["off_rush"], away["def_rush_allowed"], benchmarks["rushing"]
)

st.subheader("Game expectations")
st.caption("Enter your own projected spread and total for now. Automatic sportsbook-line retrieval is a later upgrade; no sportsbook feed is connected in this version.")
line_col1, line_col2, line_col3 = st.columns(3)
with line_col1:
    home_margin = st.number_input(
        f"{home_name} projected point margin",
        min_value=-60.0, max_value=60.0, value=0.0, step=0.5,
        help="Positive means the home team is favored; negative means the away team is favored.",
        key=f"home_margin_{away_name}_{home_name}_{season}",
    )
with line_col2:
    game_total = st.number_input(
        "Projected game total (points)",
        min_value=0.0, max_value=150.0, value=52.5, step=0.5,
        key=f"game_total_{away_name}_{home_name}_{season}",
    )
with line_col3:
    sensitivity_pct = st.slider(
        "Game-script sensitivity",
        min_value=0, max_value=20, value=8, step=1,
        help="Maximum passing/rushing mix shift at a 21-point projected margin.",
    )

home_expected_points = (game_total + home_margin) / 2
away_expected_points = (game_total - home_margin) / 2
away_adjusted = apply_game_script(away_projection, -home_margin, sensitivity_pct / 100)
home_adjusted = apply_game_script(home_projection, home_margin, sensitivity_pct / 100)

st.markdown(
    f"**Implied score:** {away_name} {away_expected_points:.1f} · "
    f"{home_name} {home_expected_points:.1f}"
)
st.caption("The projected margin redistributes a small amount of projected yardage between passing and rushing: the trailing team gets a passing nudge, while the leading team gets a rushing nudge. Combined projected yards are held constant. The game total is displayed as scoring context; it does not independently change yardage.")

st.subheader("Projected matchup")
summary = pd.DataFrame([
    {"Team": away_name, "Baseline passing": away_projection["passing"], "Adjusted passing": away_adjusted["passing"], "Baseline rushing": away_projection["rushing"], "Adjusted rushing": away_adjusted["rushing"], "Adjusted total": away_adjusted["total"]},
    {"Team": home_name, "Baseline passing": home_projection["passing"], "Adjusted passing": home_adjusted["passing"], "Baseline rushing": home_projection["rushing"], "Adjusted rushing": home_adjusted["rushing"], "Adjusted total": home_adjusted["total"]},
])
st.dataframe(summary.round(1), use_container_width=True, hide_index=True)

m1, m2, m3 = st.columns(3)
m1.metric(f"{away_name} adjusted total", f'{away_adjusted["total"]:.1f} yds', f'{away_adjusted["total"] - away_projection["total"]:+.1f} vs baseline')
m2.metric(f"{home_name} adjusted total", f'{home_adjusted["total"]:.1f} yds', f'{home_adjusted["total"] - home_projection["total"]:+.1f} vs baseline')
m3.metric("Combined adjusted yards", f'{away_adjusted["total"] + home_adjusted["total"]:.1f} yds')

st.subheader("Projection comparison")
comparison = pd.DataFrame({
    "Team": [away_name, away_name, home_name, home_name],
    "Stat": ["Passing", "Rushing", "Passing", "Rushing"],
    "Projected": [away_adjusted["passing"], away_adjusted["rushing"], home_adjusted["passing"], home_adjusted["rushing"]],
})
st.dataframe(comparison.round(1), use_container_width=True, hide_index=True)
chart_data = comparison.pivot(index="Team", columns="Stat", values="Projected")
st.bar_chart(chart_data, use_container_width=True)

st.subheader("How the model works")
st.latex(r"\\text{Projected Yards} = \\frac{\\text{Team Offensive Average} \\times \\text{Opponent Defensive Average Allowed}}{\\text{National Benchmark}}")
st.caption("Passing and rushing are first projected from team and opponent yardage, then adjusted for the expected lead/trail game script. The adjustment shifts projected yards between passing and rushing while preserving each team's combined yardage; it is a transparent heuristic, not a fitted play-by-play model. The manually entered game total provides scoring context but does not independently alter yardage. Automatic sportsbook-line retrieval, pace-based yardage adjustments, injuries, and weather are not yet included.")
