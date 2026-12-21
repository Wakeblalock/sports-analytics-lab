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
    """Apply a transparent, capped pass/rush mix adjustment for expected game script.

    Positive margin means the team is expected to lead; negative means it is
    expected to trail. This is a tunable heuristic, not a fitted prediction.
    """
    if not 0 <= sensitivity <= 0.20:
        raise ValueError("Game-script sensitivity must be between 0 and 0.20.")
    margin_scale = max(-1.0, min(1.0, team_projected_margin / 21.0))
    pass_factor = 1.0 - (margin_scale * sensitivity)
    rush_factor = 1.0 + (margin_scale * sensitivity)
    passing = projection["passing"] * pass_factor
    rushing = projection["rushing"] * rush_factor
    return {
        "passing": passing,
        "rushing": rushing,
        "total": passing + rushing,
        "pass_adjustment": passing - projection["passing"],
        "rush_adjustment": rushing - projection["rushing"],
    }
