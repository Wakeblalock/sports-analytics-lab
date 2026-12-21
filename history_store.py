"""Portable historical prediction log helpers.

CSV export/import is the durable storage mechanism for the first history
release. Streamlit session state is only a working copy and is not durable.
"""
from io import BytesIO, StringIO

import pandas as pd


HISTORY_COLUMNS = [
    "prediction_id",
    "created_at_utc",
    "season",
    "away_team",
    "home_team",
    "input_window",
    "data_provider",
    "model_version",
    "away_projected_pass",
    "away_projected_rush",
    "away_projected_total",
    "home_projected_pass",
    "home_projected_rush",
    "home_projected_total",
    "projected_home_margin",
    "projected_game_total",
    "actual_away_pass",
    "actual_away_rush",
    "actual_home_pass",
    "actual_home_rush",
    "result_entered_at_utc",
    "notes",
]


def empty_history() -> pd.DataFrame:
    """Return an empty history table with a stable column schema."""
    return pd.DataFrame(columns=HISTORY_COLUMNS)


def normalize_history(data: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalize imported or in-memory prediction records."""
    if data is None or data.empty:
        return empty_history()

    normalized = data.copy()
    for column in HISTORY_COLUMNS:
        if column not in normalized.columns:
            normalized[column] = pd.NA
    normalized = normalized[HISTORY_COLUMNS]
    normalized["prediction_id"] = normalized["prediction_id"].astype("string")
    normalized = normalized.dropna(subset=["prediction_id"])
    normalized = normalized[normalized["prediction_id"].str.strip() != ""]
    normalized = normalized.drop_duplicates(subset=["prediction_id"], keep="last")
    return normalized.reset_index(drop=True)


def merge_history(existing: pd.DataFrame, incoming: pd.DataFrame) -> pd.DataFrame:
    """Merge records by prediction ID; incoming copies replace matching rows."""
    combined = pd.concat(
        [normalize_history(existing), normalize_history(incoming)],
        ignore_index=True,
    )
    return normalize_history(combined)


def history_to_csv(data: pd.DataFrame) -> str:
    """Serialize the history table as portable UTF-8 CSV text."""
    return normalize_history(data).to_csv(index=False)


def history_from_csv(file_bytes: bytes) -> pd.DataFrame:
    """Load a history CSV, rejecting files without a prediction ID column."""
    try:
        data = pd.read_csv(BytesIO(file_bytes))
    except Exception as exc:
        raise ValueError(f"Could not read that CSV file: {exc}") from exc
    if "prediction_id" not in data.columns:
        raise ValueError("This CSV does not look like a Yardage Lab history export.")
    return normalize_history(data)
