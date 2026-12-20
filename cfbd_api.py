"""Small, cached client for CollegeFootballData game-level team statistics."""
from collections import defaultdict

import requests
import streamlit as st

BASE_URL = "https://api.collegefootballdata.com"


class CFBDAPIError(RuntimeError):
    """Readable API/configuration error for the Streamlit interface."""


def _api_key():
    try:
        key = st.secrets["CFBD_API_KEY"]
    except KeyError as exc:
        try:
            available = ", ".join(sorted(str(name) for name in st.secrets.keys())) or "(none)"
        except Exception:
            available = "(could not inspect secret names)"
        raise CFBDAPIError(
            "The app cannot find CFBD_API_KEY. Secret names visible to this running app: "
            f"{available}. This lists names only, never secret values. Check that CFBD_API_KEY "
            "is a top-level TOML key in this app's Settings → Secrets."
        ) from exc
    except Exception as exc:
        raise CFBDAPIError(
            f"Streamlit could not read its Secrets settings ({type(exc).__name__}: {exc}). "
            "Check the Secrets editor for a formatting or TOML error."
        ) from exc

    if not str(key).strip():
        raise CFBDAPIError(
            "CFBD_API_KEY exists in Secrets but its value is empty. Add the API key between quotes."
        )
    return str(key).strip()


@st.cache_data(ttl=3600, show_spinner="Loading college football statistics…")
def load_team_averages(year: int) -> dict:
    """Return per-game offensive and opponent-allowed yardage averages by team."""
    headers = {"Authorization": f"Bearer {_api_key()}", "Accept": "application/json"}
    params = {"year": year, "seasonType": "both", "classification": "fbs"}
    try:
        response = requests.get(
            f"{BASE_URL}/games/teams", headers=headers, params=params, timeout=30
        )
    except requests.RequestException as exc:
        raise CFBDAPIError(f"Could not reach CollegeFootballData: {exc}") from exc

    if response.status_code == 401:
        raise CFBDAPIError("CollegeFootballData rejected the API key (401). Check the key in Streamlit Secrets.")
    if response.status_code == 403:
        raise CFBDAPIError("CollegeFootballData denied this request (403). Your API plan may not include this endpoint.")
    if response.status_code == 429:
        raise CFBDAPIError("CollegeFootballData request limit reached (429). Wait before trying again.")
    if not response.ok:
        raise CFBDAPIError(f"CollegeFootballData returned HTTP {response.status_code}: {response.text[:250]}")

    try:
        games = response.json()
    except ValueError as exc:
        raise CFBDAPIError("CollegeFootballData returned an unreadable response.") from exc

    totals = defaultdict(lambda: {
        "off_pass": 0.0, "off_rush": 0.0, "def_pass_allowed": 0.0,
        "def_rush_allowed": 0.0, "games": 0
    })

    def game_yards(team_record):
        stats = {item.get("category"): item.get("stat") for item in team_record.get("stats", [])}
        passing = _number(stats.get("netPassingYards", stats.get("passingYards")))
        rushing = _number(stats.get("rushingYards"))
        return passing, rushing

    for game in games:
        teams = game.get("teams", [])
        if len(teams) != 2:
            continue
        first, second = teams
        first_pass, first_rush = game_yards(first)
        second_pass, second_rush = game_yards(second)
        for offense, opponent, pass_yards, rush_yards, opp_pass, opp_rush in [
            (first, second, first_pass, first_rush, second_pass, second_rush),
            (second, first, second_pass, second_rush, first_pass, first_rush),
        ]:
            name = offense.get("team")
            if not name:
                continue
            row = totals[name]
            row["off_pass"] += pass_yards
            row["off_rush"] += rush_yards
            row["def_pass_allowed"] += opp_pass
            row["def_rush_allowed"] += opp_rush
            row["games"] += 1

    return {
        team: {
            key: round(values[key] / values["games"], 2)
            for key in ("off_pass", "off_rush", "def_pass_allowed", "def_rush_allowed")
        }
        for team, values in totals.items()
        if values["games"] > 0
    }


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
