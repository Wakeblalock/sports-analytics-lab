"""Small, cached client for CollegeFootballData game-level team statistics."""
from collections import defaultdict

import requests
import streamlit as st

BASE_URL = "https://api.collegefootballdata.com"


class CFBDAPIError(RuntimeError):
    """Readable API/configuration error for the Streamlit interface."""


def _api_key():
    """Read the configured CFBD key and report configuration errors safely."""
    try:
        matching_name = next(
            (name for name in st.secrets.keys() if str(name).strip() == "CFBD_API_KEY"),
            None,
        )
        if matching_name is None:
            available = ", ".join(sorted(str(name) for name in st.secrets.keys())) or "(none)"
            raise CFBDAPIError(
                "CFBD_API_KEY is not present as a top-level secret. "
                f"Visible secret names: {available}."
            )
        key = st.secrets[matching_name]
    except CFBDAPIError:
        raise
    except Exception as exc:
        raise CFBDAPIError(
            f"Streamlit found the secret name but could not read its value "
            f"({type(exc).__name__}: {exc}). Check the Secrets TOML formatting."
        ) from exc

    if key is None or not str(key).strip():
        raise CFBDAPIError("CFBD_API_KEY is present but its value is empty. Add the key between quotes.")
    return str(key).strip()


@st.cache_data(ttl=3600, show_spinner="Loading college football statistics…")
def load_team_averages(year: int) -> dict:
    """Return season averages, recent medians, and opponent-adjusted inputs."""
    headers = {"Authorization": f"Bearer {_api_key()}", "Accept": "application/json"}
    all_games = []
    seen_game_ids = set()

    for week in range(1, 17):
        params = {"year": year, "week": week, "seasonType": "both", "classification": "fbs"}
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
            raise CFBDAPIError(
                f"CollegeFootballData returned HTTP {response.status_code} for week {week}: "
                f"{response.text[:250]}"
            )
        try:
            week_games = response.json()
        except ValueError as exc:
            raise CFBDAPIError(f"CollegeFootballData returned an unreadable response for week {week}.") from exc

        for game in week_games:
            game_id = game.get("id")
            if game_id is None or game_id not in seen_game_ids:
                all_games.append(game)
                if game_id is not None:
                    seen_game_ids.add(game_id)

    totals = defaultdict(lambda: {
        "off_pass": 0.0, "off_rush": 0.0, "def_pass_allowed": 0.0,
        "def_rush_allowed": 0.0,
        "plays_for": 0.0, "plays_against": 0.0,
        "pass_attempts": 0.0, "rush_attempts": 0.0,
        "games": 0, "game_rows": []
    })

    def game_yards(team_record):
        stats = {item.get("category"): item.get("stat") for item in team_record.get("stats", [])}
        passing = _number(stats.get("netPassingYards", stats.get("passingYards")))
        rushing = _number(stats.get("rushingYards"))
        pass_attempts = _number(stats.get("passAttempts"))
        rush_attempts = _number(stats.get("rushingAttempts"))
        reported_plays = _number(stats.get("totalPlays"))
        plays = reported_plays if reported_plays > 0 else pass_attempts + rush_attempts
        return passing, rushing, pass_attempts, rush_attempts, plays

    for game in all_games:
        teams = game.get("teams", [])
        if len(teams) != 2:
            continue
        first, second = teams
        first_pass, first_rush, first_pa, first_ra, first_plays = game_yards(first)
        second_pass, second_rush, second_pa, second_ra, second_plays = game_yards(second)
        for offense, opponent, pass_yards, rush_yards, opp_pass, opp_rush, pass_attempts, rush_attempts, plays_for, plays_against in [
            (first, second, first_pass, first_rush, second_pass, second_rush, first_pa, first_ra, first_plays, second_plays),
            (second, first, second_pass, second_rush, first_pass, first_rush, second_pa, second_ra, second_plays, first_plays),
        ]:
            name = offense.get("team")
            opponent_name = opponent.get("team")
            if not name or not opponent_name:
                continue
            row = totals[name]
            row["off_pass"] += pass_yards
            row["off_rush"] += rush_yards
            row["def_pass_allowed"] += opp_pass
            row["def_rush_allowed"] += opp_rush
            row["plays_for"] += plays_for
            row["plays_against"] += plays_against
            row["pass_attempts"] += pass_attempts
            row["rush_attempts"] += rush_attempts
            row["games"] += 1
            row["game_rows"].append({
                "week": game.get("week", 0) or 0,
                "opponent": opponent_name,
                "off_pass": pass_yards,
                "off_rush": rush_yards,
                "def_pass_allowed": opp_pass,
                "def_rush_allowed": opp_rush,
                "plays_for": plays_for,
                "pass_attempts": pass_attempts,
                "rush_attempts": rush_attempts,
            })

    stat_keys = ("off_pass", "off_rush", "def_pass_allowed", "def_rush_allowed")
    result = {}
    for team, values in totals.items():
        if values["games"] == 0:
            continue
        result[team] = {key: round(values[key] / values["games"], 2) for key in stat_keys}
        result[team]["games_played"] = values["games"]
        for key in ("plays_for", "plays_against", "pass_attempts", "rush_attempts"):
            result[team][f"{key}_per_game"] = round(values[key] / values["games"], 2)
        ordered_games = sorted(values["game_rows"], key=lambda row: row["week"])
        recent_games = ordered_games[-5:]
        result[team]["recent_games"] = len(recent_games)
        for key in ("plays_for", "pass_attempts", "rush_attempts"):
            recent_values = sorted(row[key] for row in recent_games)
            middle = len(recent_values) // 2
            median = recent_values[middle] if len(recent_values) % 2 else (recent_values[middle - 1] + recent_values[middle]) / 2
            result[team][f"recent_{key}_per_game"] = round(median, 2)
        for key in stat_keys:
            recent_values = sorted(row[key] for row in recent_games)
            middle = len(recent_values) // 2
            median = recent_values[middle] if len(recent_values) % 2 else (recent_values[middle - 1] + recent_values[middle]) / 2
            result[team][f"recent_{key}"] = round(median, 2)

    # Normalize each team's production/allowance against the quality of the
    # opponents it faced. A value above the benchmark indicates a tougher-than-
    # average opponent group for that category.
    benchmarks = {"pass": 225.0, "rush": 150.0}
    for team, values in totals.items():
        opponents = [row["opponent"] for row in values["game_rows"] if row["opponent"] in result]
        if not opponents:
            continue
        opponent_def_pass = sum(result[name]["def_pass_allowed"] for name in opponents) / len(opponents)
        opponent_def_rush = sum(result[name]["def_rush_allowed"] for name in opponents) / len(opponents)
        opponent_off_pass = sum(result[name]["off_pass"] for name in opponents) / len(opponents)
        opponent_off_rush = sum(result[name]["off_rush"] for name in opponents) / len(opponents)
        result[team]["adjusted_off_pass"] = round(result[team]["off_pass"] * benchmarks["pass"] / max(opponent_def_pass, 1), 2)
        result[team]["adjusted_off_rush"] = round(result[team]["off_rush"] * benchmarks["rush"] / max(opponent_def_rush, 1), 2)
        result[team]["adjusted_def_pass_allowed"] = round(result[team]["def_pass_allowed"] * benchmarks["pass"] / max(opponent_off_pass, 1), 2)
        result[team]["adjusted_def_rush_allowed"] = round(result[team]["def_rush_allowed"] * benchmarks["rush"] / max(opponent_off_rush, 1), 2)
    return result


@st.cache_data(ttl=3600, show_spinner="Loading game schedule…")
def load_game_schedule(year: int) -> list:
    """Return the selected season's FBS schedule from CFBD."""
    headers = {"Authorization": f"Bearer {_api_key()}", "Accept": "application/json"}
    try:
        response = requests.get(
            f"{BASE_URL}/games",
            headers=headers,
            params={"year": year, "seasonType": "both", "classification": "fbs"},
            timeout=30,
        )
    except requests.RequestException as exc:
        raise CFBDAPIError(f"Could not load the game schedule: {exc}") from exc

    if response.status_code == 401:
        raise CFBDAPIError("CollegeFootballData rejected the API key while loading the schedule (401).")
    if response.status_code == 403:
        raise CFBDAPIError("CollegeFootballData denied schedule access (403).")
    if response.status_code == 429:
        raise CFBDAPIError("CollegeFootballData request limit reached while loading the schedule (429).")
    if not response.ok:
        raise CFBDAPIError(
            f"CollegeFootballData returned HTTP {response.status_code} for the schedule: "
            f"{response.text[:250]}"
        )
    try:
        games = response.json()
    except ValueError as exc:
        raise CFBDAPIError("CollegeFootballData returned an unreadable schedule response.") from exc
    return games if isinstance(games, list) else []


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
