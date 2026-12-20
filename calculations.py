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
