import pandas as pd
import streamlit as st

from calculations import project_yards
from sample_data import NATIONAL_BENCHMARKS, TEAM_STATS, SAMPLE_MATCHUP

st.set_page_config(page_title="College Football Yardage Lab", page_icon="🏈", layout="wide")
st.title("🏈 College Football Yardage Lab")
st.caption("V0.1 · Sample-data prototype · Not live betting or game data")

st.sidebar.header("Model settings")
st.sidebar.write("Edit the team inputs below. Projections update automatically.")
st.sidebar.subheader("National benchmarks")
benchmarks = {}
for stat, default in NATIONAL_BENCHMARKS.items():
    benchmarks[stat] = st.sidebar.number_input(
        f"{stat.title()} benchmark (yards/game)", min_value=1.0,
        max_value=1000.0, value=float(default), step=1.0
    )

st.subheader("Matchup")
team_names = list(TEAM_STATS)
default_away = team_names.index(SAMPLE_MATCHUP["away"])
default_home = team_names.index(SAMPLE_MATCHUP["home"])
c1, c2 = st.columns(2)
with c1:
    away_name = st.selectbox("Away team", team_names, index=default_away)
with c2:
    home_options = [name for name in team_names if name != away_name]
    home_name = st.selectbox("Home team", home_options, index=home_options.index(SAMPLE_MATCHUP["home"]) if SAMPLE_MATCHUP["home"] in home_options else 0)

st.info("All starting figures are illustrative sample data. Replace them with verified season or game-level data before relying on the outputs.")

st.subheader("Editable team statistics")
edit_cols = st.columns(2)
edited = {}
for col, team_name in zip(edit_cols, [away_name, home_name]):
    with col:
        st.markdown(f"**{team_name}**")
        original = TEAM_STATS[team_name]
        edited[team_name] = {}
        for key, label in [
            ("off_pass", "Offense: passing yards/game"),
            ("off_rush", "Offense: rushing yards/game"),
            ("def_pass_allowed", "Defense: passing yards allowed/game"),
            ("def_rush_allowed", "Defense: rushing yards allowed/game"),
            ("actual_pass", "Actual passing yards (sample)"),
            ("actual_rush", "Actual rushing yards (sample)"),
        ]:
            edited[team_name][key] = st.number_input(
                label, min_value=0.0, max_value=1000.0,
                value=float(original[key]), step=1.0, key=f"{team_name}_{key}"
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

st.subheader("Projection vs. sample actuals")
comparison = pd.DataFrame({
    "Team": [away_name, away_name, home_name, home_name],
    "Stat": ["Passing", "Rushing", "Passing", "Rushing"],
    "Projected": [away_projection["passing"], away_projection["rushing"], home_projection["passing"], home_projection["rushing"]],
    "Actual (sample)": [away["actual_pass"], away["actual_rush"], home["actual_pass"], home["actual_rush"]],
})
st.dataframe(comparison.round(1), use_container_width=True, hide_index=True)
chart_data = comparison.set_index(["Team", "Stat"])
st.bar_chart(chart_data[["Projected", "Actual (sample)"]], use_container_width=True)

st.subheader("How the model works")
st.latex(r"\text{Projected Yards} = \frac{\text{Team Offensive Average} \times \text{Opponent Defensive Average Allowed}}{\text{National Benchmark}}")
st.caption("Passing and rushing are calculated separately, then added for projected total offensive yards. This simple baseline does not yet adjust for pace, opponent strength beyond the supplied averages, injuries, weather, or game script.")
