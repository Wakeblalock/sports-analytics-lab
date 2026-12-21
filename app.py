import pandas as pd
import streamlit as st

from calculations import project_yards
from cfbd_api import CFBDAPIError, load_team_averages
from sample_data import NATIONAL_BENCHMARKS, TEAM_STATS, SAMPLE_MATCHUP

st.set_page_config(page_title="College Football Yardage Lab", page_icon="🏈", layout="wide")
st.title("🏈 College Football Yardage Lab")
st.caption("V0.4 · Live team data · Recent-form medians and opponent adjustments")

st.sidebar.header("Data source")
season = st.sidebar.selectbox("Season", [2026, 2025, 2024], index=0)
use_live = st.sidebar.toggle("Use CollegeFootballData live data", value=True)
st.sidebar.caption("Live data requires CFBD_API_KEY in Streamlit App Settings → Secrets.")

team_data = None
data_error = None
if use_live:
    try:
        team_data = load_team_averages(season)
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

st.subheader("Projected matchup")
summary = pd.DataFrame([
    {"Team": away_name, "Passing projection": away_projection["passing"], "Rushing projection": away_projection["rushing"], "Total projection": away_projection["total"], "Opponent pass yards allowed": home["def_pass_allowed"], "Opponent rush yards allowed": home["def_rush_allowed"]},
    {"Team": home_name, "Passing projection": home_projection["passing"], "Rushing projection": home_projection["rushing"], "Total projection": home_projection["total"], "Opponent pass yards allowed": away["def_pass_allowed"], "Opponent rush yards allowed": away["def_rush_allowed"]},
])
st.dataframe(summary.round(1), use_container_width=True, hide_index=True)

m1, m2, m3 = st.columns(3)
m1.metric(f"{away_name} projected total", f'{away_projection["total"]:.1f} yds')
m2.metric(f"{home_name} projected total", f'{home_projection["total"]:.1f} yds')
m3.metric("Combined projected yards", f'{away_projection["total"] + home_projection["total"]:.1f} yds')

st.subheader("Projection comparison")
comparison = pd.DataFrame({
    "Team": [away_name, away_name, home_name, home_name],
    "Stat": ["Passing", "Rushing", "Passing", "Rushing"],
    "Projected": [away_projection["passing"], away_projection["rushing"], home_projection["passing"], home_projection["rushing"]],
})
st.dataframe(comparison.round(1), use_container_width=True, hide_index=True)
chart_data = comparison.pivot(index="Team", columns="Stat", values="Projected")
st.bar_chart(chart_data, use_container_width=True)

st.subheader("How the model works")
st.latex(r"\\text{Projected Yards} = \\frac{\\text{Team Offensive Average} \\times \\text{Opponent Defensive Average Allowed}}{\\text{National Benchmark}}")
st.caption("Passing and rushing are calculated separately, then added for total offensive yards. Choose full-season averages, the median of each team's most recent five games, or season averages normalized for opponent strength. Opponent adjustments are an initial schedule-strength estimate, not a full opponent-adjusted efficiency model. This version does not yet adjust for pace, injuries, weather, or game script.")
