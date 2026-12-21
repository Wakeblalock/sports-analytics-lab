from datetime import datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from calculations import apply_game_script, project_yards
from data_provider import CFBDAPIError, get_schedule, get_team_data
from history_store import empty_history, history_from_csv, history_to_csv, merge_history, normalize_history
from sample_data import NATIONAL_BENCHMARKS, TEAM_STATS, SAMPLE_MATCHUP

st.set_page_config(page_title="College Football Yardage Lab", page_icon="🏈", layout="wide")

# First visual pass: dark, high-contrast dashboard styling that stays responsive on iPad.
st.markdown("""
<style>
/* Compact, high-legibility typography inspired by the user's reference screenshot. */
html, body, [class*="st-"], [data-testid="stAppViewContainer"] {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}
.stApp { background: #101112; color: #eeeeef; font-size: 14px; }
.block-container { padding-top: 1.1rem; padding-bottom: 2.5rem; max-width: 1500px; }
[data-testid="stSidebar"] { background: #141516; border-right: 1px solid #303234; }
h1 { color: #f4f4f5 !important; font-size: 1.75rem !important; line-height: 1.2 !important; letter-spacing: -0.025em; }
h2 { color: #f4f4f5 !important; font-size: 1.25rem !important; line-height: 1.25 !important; letter-spacing: -0.02em; margin-top: 1.15rem; }
h3 { color: #f4f4f5 !important; font-size: 1.05rem !important; line-height: 1.3 !important; letter-spacing: -0.015em; }
p, label, [data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"] { font-size: 0.88rem; line-height: 1.42; color: #b8b9bb; }
[data-testid="stCaptionContainer"] { font-size: 0.76rem; }
[data-testid="stMetric"] { background: #191a1b; border: 1px solid #343638; padding: 11px 12px; border-radius: 10px; }
[data-testid="stMetricLabel"] { color: #a5a6a8 !important; font-size: 0.76rem !important; }
[data-testid="stMetricValue"] { color: #f5f5f5 !important; font-size: 1.55rem !important; font-weight: 650; }
[data-testid="stMetricDelta"] { font-size: .72rem !important; }
div[data-testid="stDataFrame"] { border: 1px solid #343638; border-radius: 10px; overflow: hidden; }
.stButton > button, .stDownloadButton > button { border-radius: 8px; border: 1px solid #454749; background: #1b1c1d; color: #eeeeef; font-size: 0.84rem; font-weight: 600; min-height: 2.4rem; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color: #77797c; color: #ffffff; }
.stButton > button[kind="primary"] { background: #23866b; border-color: #2caa87; color: white; }
[data-testid="stVerticalBlockBorderWrapper"] { background: #151617; border-color: #36383a; border-radius: 11px; }
[data-baseweb="select"] > div, [data-baseweb="input"] > div { background: #1a1b1c; border-color: #424446; font-size: 0.86rem; }
hr { border-color: #303234; }
small, .stCaption { color: #929497 !important; }
</style>
<div style="background:linear-gradient(110deg,#162b43,#102034 62%,#173a3b); border:1px solid #31506a; border-radius:18px; padding:24px 26px; margin:0 0 22px 0;">
  <div style="font-size:12px; letter-spacing:2px; text-transform:uppercase; color:#8fb8ca; font-weight:700;">Football analytics workspace · V1.0 visual preview</div>
  <div style="font-size:clamp(28px,4vw,42px); line-height:1.1; font-weight:800; color:#f5f8fc; margin-top:8px;">College Football Yardage Lab <span style="white-space:nowrap;">🏈</span></div>
  <div style="font-size:15px; color:#b9cadd; margin-top:9px;">Matchup intelligence · Yardage projections · Historical validation</div>
</div>
""", unsafe_allow_html=True)
st.caption("V0.9 engine · First dashboard styling pass · Live data, game context and prediction history")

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

st.sidebar.header("Display preferences")
display_mode = st.sidebar.radio(
    "Information density",
    ["Essentials", "Standard", "Advanced"],
    index=1,
    help="Essentials keeps the main projections prominent. Standard adds supporting comparisons. Advanced exposes fuller diagnostics and model details.",
)
show_diagnostics = display_mode in ("Standard", "Advanced")
show_advanced = display_mode == "Advanced"

st.sidebar.subheader("Optional panels")
show_advantage_panel = st.sidebar.checkbox("Matchup advantage", value=True)
show_projection_chart = st.sidebar.checkbox("Projection chart", value=True)
show_history_panel = st.sidebar.checkbox("Prediction history", value=True)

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

if team_data and show_advanced:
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
st.caption("The two team cards show the game-script-adjusted yardage projection. Baseline totals remain available for comparison.")

away_card, home_card = st.columns(2, gap="large")
with away_card:
    with st.container(border=True):
        st.markdown(f"### ✈️ {away_name}")
        st.caption("AWAY TEAM · PROJECTED YARDAGE")
        a1, a2, a3 = st.columns(3)
        a1.metric("Passing", f'{away_adjusted["passing"]:.1f}', f'{away_adjusted["passing"] - away_projection["passing"]:+.1f}')
        a2.metric("Rushing", f'{away_adjusted["rushing"]:.1f}', f'{away_adjusted["rushing"] - away_projection["rushing"]:+.1f}')
        a3.metric("Total", f'{away_adjusted["total"]:.1f}', f'{away_adjusted["total"] - away_projection["total"]:+.1f}')
with home_card:
    with st.container(border=True):
        st.markdown(f"### 🏠 {home_name}")
        st.caption("HOME TEAM · PROJECTED YARDAGE")
        h1, h2, h3 = st.columns(3)
        h1.metric("Passing", f'{home_adjusted["passing"]:.1f}', f'{home_adjusted["passing"] - home_projection["passing"]:+.1f}')
        h2.metric("Rushing", f'{home_adjusted["rushing"]:.1f}', f'{home_adjusted["rushing"] - home_projection["rushing"]:+.1f}')
        h3.metric("Total", f'{home_adjusted["total"]:.1f}', f'{home_adjusted["total"] - home_projection["total"]:+.1f}')

st.metric("Combined projected yardage", f'{away_adjusted["total"] + home_adjusted["total"]:.1f} yds')

if show_advantage_panel:
    st.subheader("Matchup advantage")
    st.caption(
        "The bar shows the relative yardage edge in each category. Green identifies the team with the higher projection; "
        "stronger color indicates a larger gap. This is a yardage comparison, not a betting edge or win probability."
    )
    
    advantage_rows = [
        ("Passing yards", away_adjusted["passing"], home_adjusted["passing"]),
        ("Rushing yards", away_adjusted["rushing"], home_adjusted["rushing"]),
        ("Total yards", away_adjusted["total"], home_adjusted["total"]),
    ]
    for label, away_value, home_value in advantage_rows:
        difference = away_value - home_value
        total_compared = max(away_value + home_value, 1.0)
        edge_pct = min(abs(difference) / total_compared, 0.50)
        bar_width = edge_pct * 100.0
        if abs(difference) < 1.0:
            leader_text = "Essentially even"
            fill_color = "#777b80"
            bar_width = 2.0
            alignment = "center"
        elif difference > 0:
            leader_text = f"{away_name} leads by {abs(difference):.1f} yds"
            intensity = min(1.0, edge_pct / 0.30)
            fill_color = f"rgb({int(42 - 20 * intensity)}, {int(150 + 55 * intensity)}, {int(112 + 25 * intensity)})"
            alignment = "left"
        else:
            leader_text = f"{home_name} leads by {abs(difference):.1f} yds"
            intensity = min(1.0, edge_pct / 0.30)
            fill_color = f"rgb({int(42 - 20 * intensity)}, {int(150 + 55 * intensity)}, {int(112 + 25 * intensity)})"
            alignment = "right"
        st.markdown(f"**{label}** · {leader_text}")
        if alignment == "left":
            bar_html = f'<div style="height:10px;width:{bar_width:.1f}%;background:{fill_color};border-radius:999px;"></div>'
        elif alignment == "right":
            bar_html = f'<div style="height:10px;width:{bar_width:.1f}%;background:{fill_color};border-radius:999px;margin-left:auto;"></div>'
        else:
            bar_html = f'<div style="height:10px;width:{bar_width:.1f}%;background:{fill_color};border-radius:999px;margin:0 auto;"></div>'
        st.markdown(
            f'<div style="height:12px;background:#292b2d;border:1px solid #3a3c3f;border-radius:999px;overflow:hidden;">{bar_html}</div>',
            unsafe_allow_html=True,
        )
        left, right = st.columns(2)
        left.caption(f"{away_name}: {away_value:.1f} yds")
        right.caption(f"{home_name}: {home_value:.1f} yds")
        st.markdown("<div style='height:5px'></div>", unsafe_allow_html=True)

if show_diagnostics:
    st.subheader("Projection comparison")
    comparison = pd.DataFrame({
        "Team": [away_name, away_name, home_name, home_name],
        "Stat": ["Passing", "Rushing", "Passing", "Rushing"],
        "Projected": [away_adjusted["passing"], away_adjusted["rushing"], home_adjusted["passing"], home_adjusted["rushing"]],
    })
    st.dataframe(comparison.round(1), use_container_width=True, hide_index=True)
    if show_projection_chart:
        chart_data = comparison.pivot(index="Team", columns="Stat", values="Projected")
        st.bar_chart(chart_data, use_container_width=True)
        

if show_history_panel:
    st.subheader("Historical prediction log")
    st.caption(
        "Save a snapshot before kickoff, then enter the actual passing and rushing yards after the game. "
        "Export your CSV regularly: session history is temporary until you download it."
    )
    
    if "prediction_history" not in st.session_state:
        st.session_state.prediction_history = empty_history()
    
    if st.button("Save this pregame prediction", type="primary"):
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        record = {
            "prediction_id": str(uuid4()),
            "created_at_utc": created_at,
            "season": season,
            "away_team": away_name,
            "home_team": home_name,
            "input_window": input_window,
            "data_provider": "CFBD" if team_data else "Sample data",
            "model_version": "V0.9",
            "away_projected_pass": round(away_adjusted["passing"], 2),
            "away_projected_rush": round(away_adjusted["rushing"], 2),
            "away_projected_total": round(away_adjusted["total"], 2),
            "home_projected_pass": round(home_adjusted["passing"], 2),
            "home_projected_rush": round(home_adjusted["rushing"], 2),
            "home_projected_total": round(home_adjusted["total"], 2),
            "projected_home_margin": round(home_margin, 2),
            "projected_game_total": round(game_total, 2),
            "actual_away_pass": pd.NA,
            "actual_away_rush": pd.NA,
            "actual_home_pass": pd.NA,
            "actual_home_rush": pd.NA,
            "result_entered_at_utc": pd.NA,
            "notes": "",
        }
        st.session_state.prediction_history = merge_history(
            st.session_state.prediction_history,
            pd.DataFrame([record]),
        )
        st.success("Pregame prediction saved to this session. Download the CSV to keep it permanently.")
    
    history = normalize_history(st.session_state.prediction_history)
    st.session_state.prediction_history = history
    
    if not history.empty:
        st.markdown("**Saved predictions**")
        display = history[[
            "created_at_utc", "season", "away_team", "home_team",
            "away_projected_total", "home_projected_total",
            "actual_away_pass", "actual_away_rush",
            "actual_home_pass", "actual_home_rush",
        ]].copy()
        display = display.rename(columns={
            "created_at_utc": "Saved (UTC)",
            "season": "Season",
            "away_team": "Away",
            "home_team": "Home",
            "away_projected_total": "Away projected total",
            "home_projected_total": "Home projected total",
            "actual_away_pass": "Away actual pass",
            "actual_away_rush": "Away actual rush",
            "actual_home_pass": "Home actual pass",
            "actual_home_rush": "Home actual rush",
        })
        st.dataframe(display, use_container_width=True, hide_index=True)
    
        st.markdown("**Enter a game's actual results**")
        record_ids = history["prediction_id"].astype(str).tolist()
        def record_label(record_id):
            row = history.loc[history["prediction_id"].astype(str) == record_id].iloc[0]
            return f"{row['away_team']} at {row['home_team']} · {row['season']} · {str(row['created_at_utc'])[:10]}"
        selected_id = st.selectbox("Select saved matchup", record_ids, format_func=record_label)
        selected_row = history.loc[history["prediction_id"].astype(str) == selected_id].iloc[0]
        result_cols = st.columns(4)
        actual_values = {}
        for col, field, label in [
            (result_cols[0], "actual_away_pass", f"{selected_row['away_team']} passing"),
            (result_cols[1], "actual_away_rush", f"{selected_row['away_team']} rushing"),
            (result_cols[2], "actual_home_pass", f"{selected_row['home_team']} passing"),
            (result_cols[3], "actual_home_rush", f"{selected_row['home_team']} rushing"),
        ]:
            with col:
                existing_value = selected_row[field]
                default_value = 0.0 if pd.isna(existing_value) else float(existing_value)
                actual_values[field] = st.number_input(
                    label, min_value=0.0, max_value=1500.0,
                    value=default_value, step=1.0, key=f"result_{selected_id}_{field}",
                )
        result_note = st.text_input(
            "Result notes (optional)",
            value="" if pd.isna(selected_row["notes"]) else str(selected_row["notes"]),
            key=f"result_note_{selected_id}",
        )
        if st.button("Save actual game results"):
            updated_history = history.copy()
            mask = updated_history["prediction_id"].astype(str) == selected_id
            for field, value in actual_values.items():
                updated_history.loc[mask, field] = value
            updated_history.loc[mask, "result_entered_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            updated_history.loc[mask, "notes"] = result_note
            st.session_state.prediction_history = normalize_history(updated_history)
            st.success("Actual results saved in this session. Export the updated CSV to preserve them.")
    
    else:
        st.info("No predictions saved yet. Save a pregame prediction to start your history.")
    
    st.markdown("**Export or restore your history**")
    export_col, import_col = st.columns(2)
    with export_col:
        st.download_button(
            "Download history CSV",
            data=history_to_csv(st.session_state.prediction_history),
            file_name="yardage_lab_prediction_history.csv",
            mime="text/csv",
            use_container_width=True,
            disabled=st.session_state.prediction_history.empty,
        )
    with import_col:
        uploaded_history = st.file_uploader(
            "Import a previous history CSV",
            type=["csv"],
            key="history_csv_upload",
        )
        if uploaded_history is not None:
            try:
                imported = history_from_csv(uploaded_history.getvalue())
                st.session_state.prediction_history = merge_history(
                    st.session_state.prediction_history, imported
                )
                st.success(f"Imported/merged {len(imported)} prediction records. Download the merged file to keep it.")
            except ValueError as exc:
                st.error(str(exc))
    

st.caption(
    "Storage note: this first release keeps records in the active app session. "
    "Streamlit Cloud may discard session data when the app restarts. CSV export/import is the durable backup; "
    "a hosted database can replace this in a later release."
)

if show_advanced:
    st.subheader("How the model works")
    st.latex(r"\\text{Projected Yards} = \\frac{\\text{Team Offensive Average} \\times \\text{Opponent Defensive Average Allowed}}{\\text{National Benchmark}}")
    st.caption("Passing and rushing are first projected from team and opponent yardage, then adjusted for the expected lead/trail game script. The adjustment shifts projected yards between passing and rushing while preserving each team's combined yardage; it is a transparent heuristic, not a fitted play-by-play model. The manually entered game total provides scoring context but does not independently alter yardage. Automatic sportsbook-line retrieval, pace-based yardage adjustments, injuries, and weather are not yet included.")
