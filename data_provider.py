"""Provider-independent interface for football data.

The dashboard imports this module rather than a vendor-specific client.
Provider adapters must return the normalized schemas documented below.
"""
import streamlit as st

from cfbd_api import CFBDAPIError
from cfbd_api import load_game_schedule as _cfbd_load_game_schedule
from cfbd_api import load_team_averages as _cfbd_load_team_averages


SUPPORTED_PROVIDERS = {"cfbd"}


def active_provider() -> str:
    """Return configured provider name; CFBD remains the default."""
    try:
        provider = str(st.secrets.get("FOOTBALL_DATA_PROVIDER", "cfbd")).strip().lower()
    except Exception:
        provider = "cfbd"
    if provider not in SUPPORTED_PROVIDERS:
        available = ", ".join(sorted(SUPPORTED_PROVIDERS))
        raise CFBDAPIError(
            f"Unsupported football data provider '{provider}'. "
            f"Configured adapters: {available}."
        )
    return provider


def get_team_data(season: int) -> dict:
    """Normalized team data keyed by canonical team name.

    Required per-team fields:
      off_pass, off_rush, def_pass_allowed, def_rush_allowed,
      games_played, plays_for_per_game, pass_attempts_per_game,
      rush_attempts_per_game.
    Optional fields may include recent_* and adjusted_* metrics.
    """
    provider = active_provider()
    if provider == "cfbd":
        return _cfbd_load_team_averages(season)
    raise CFBDAPIError(f"No adapter is implemented for provider '{provider}'.")


def get_schedule(season: int) -> list:
    """Normalized schedule rows.

    Required fields: homeTeam, awayTeam.
    Optional fields: startDate (ISO-8601), week, venue, neutralSite.
    """
    provider = active_provider()
    if provider == "cfbd":
        return _cfbd_load_game_schedule(season)
    raise CFBDAPIError(f"No schedule adapter is implemented for provider '{provider}'.")
