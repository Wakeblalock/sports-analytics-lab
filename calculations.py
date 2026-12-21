"""Reusable calculations for College Football Yardage Lab."""


def project_stat(offensive_average: float, opponent_allowed_average: float, national_benchmark: float) -> float:
    """Project a stat using the lab's baseline multiplicative formula."""
    if national_benchmark <= 0:
        raise ValueError("National benchmark must be greater than zero.")
    if offensive_average < 0 or opponent_allowed_average < 0:
        raise ValueError("Yardage inputs cannot be negative.")
    return (offensive_average * opponent_allowed_average) / national_benchmark


def project_yards(
    offensive_pass: float,
    opponent_pass_allowed: float,
    passing_benchmark: float,
    offensive_rush: float,
    opponent_rush_allowed: float,
    rushing_benchmark: float,
) -> dict[str, float]:
    passing = project_stat(offensive_pass, opponent_pass_allowed, passing_benchmark)
    rushing = project_stat(offensive_rush, opponent_rush_allowed, rushing_benchmark)
    return {"passing": passing, "rushing": rushing, "total": passing + rushing}


def apply_game_script(
    projection: dict[str, float],
    team_projected_margin: float,
    sensitivity: float = 0.08,
) -> dict[str, float]:
    """Redistribute projected yards between passing and rushing by game script.

    Positive margin means the team is expected to lead; negative means it is
    expected to trail. The adjustment preserves the team's original combined
    yardage projection. Sensitivity is a heuristic, not a fitted prediction.
    """
    if not 0 <= sensitivity <= 0.20:
        raise ValueError("Game-script sensitivity must be between 0 and 0.20.")

    passing_base = max(0.0, float(projection["passing"]))
    rushing_base = max(0.0, float(projection["rushing"]))
    total_base = passing_base + rushing_base
    margin_scale = max(-1.0, min(1.0, team_projected_margin / 21.0))

    # Shift a bounded share of total yards from one category to the other.
    # A trailing team shifts toward passing; a leading team shifts toward rushing.
    shift = total_base * sensitivity * margin_scale
    passing = min(total_base, max(0.0, passing_base - shift))
    rushing = total_base - passing

    return {
        "passing": passing,
        "rushing": rushing,
        "total": total_base,
        "pass_adjustment": passing - passing_base,
        "rush_adjustment": rushing - rushing_base,
    }
