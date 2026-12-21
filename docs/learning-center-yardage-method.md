# Learning Center — Yardage Projection Method

**Project:** College Football Yardage Lab  
**Document status:** First working methodology guide  
**Applies to:** Current baseline projection and game-script adjustment in `calculations.py`

This guide explains what the current model calculates, what information it needs, why those inputs matter, and what the results do—and do not—mean. It describes the implementation that exists today, not a future or more sophisticated model.

---

## 1. What question does this model answer?

The current model estimates a team's passing yards and rushing yards for a matchup by combining:

1. The team's offensive production.
2. The opponent's defensive yards allowed.
3. A national benchmark for that yardage category.

It calculates passing and rushing separately, then adds them to produce projected total offensive yards.

The result is a **yardage projection**, not a prediction of the game's winner, a probability, or proof that a sportsbook line is mispriced.

## 2. The baseline formula

For either passing or rushing:

`Projected Yards = (Team Offensive Average × Opponent Defensive Average Allowed) ÷ National Benchmark`

In plain English:

- **Team Offensive Average:** how many yards per game the offense has produced in the selected data window.
- **Opponent Defensive Average Allowed:** how many yards per game the opponent has allowed in that category.
- **National Benchmark:** the reference yardage level used to put the two team rates on a common scale.

The model uses the same structure for passing and rushing, but each category has its own inputs and benchmark.

### Why multiply and divide?

The offensive average represents the team's own production level. The opponent-allowed average represents the defensive environment it is facing. Multiplying combines those two signals. Dividing by the national benchmark scales the result back to a yardage estimate rather than leaving it as a product of two averages.

This is a transparent baseline formula. It is not a regression model, a play-by-play simulation, or a fully calibrated opponent-adjusted efficiency system.

## 3. Worked example

The following numbers are illustrative—not live team statistics.

### Passing projection

- Team passing average: 260 yards per game
- Opponent passing yards allowed: 245 yards per game
- Passing benchmark: 225 yards per game

Calculation:

`(260 × 245) ÷ 225 = 282.9`

**Baseline passing projection: approximately 283 yards.**

### Rushing projection

- Team rushing average: 165 yards per game
- Opponent rushing yards allowed: 140 yards per game
- Rushing benchmark: 150 yards per game

Calculation:

`(165 × 140) ÷ 150 = 154.0`

**Baseline rushing projection: 154 yards.**

### Total projection

`282.9 + 154.0 = 436.9`

**Baseline total offensive yardage projection: approximately 437 yards.**

The total is the sum of the passing and rushing projections. It is not a separate independent calculation.

## 4. What is the national benchmark doing?

The benchmark is the scaling reference in the denominator.

In the current prototype, the default benchmarks documented in the project are:

- Passing: 225 yards per game
- Rushing: 150 yards per game

They are editable defaults. They are not automatically recalculated from the live season at this stage.

If the benchmark changes while the two team averages remain the same, the projection changes. A larger benchmark produces a smaller projection; a smaller benchmark produces a larger projection. That makes benchmark choice important and something we should validate rather than treat as a harmless setting.

## 5. Recent form: average versus median

The app supports a full-season view and a recent-five-game view. The recent-five-game option uses the **median** rather than the mean.

- **Mean (average):** add the game values and divide by the number of games.
- **Median:** sort the game values and select the middle value (or the midpoint of the two middle values when there is an even number).

The median is less affected by one unusually large or small game. That can make it useful for describing a team's recent typical performance. It does not automatically make a projection more accurate; that has to be tested against actual results.

## 6. Opponent-strength adjustment: current limitation

The current opponent-strength normalization is an initial schedule adjustment based on opponents' season offensive and defensive yardage averages.

It is **not** a complete opponent-adjusted efficiency model. It does not yet solve a full system of interdependent team strengths, and incomplete opponent coverage or uneven schedules can affect the estimate.

That distinction matters: the app can display adjusted inputs, but we should not describe them as a definitive measure of team strength.

## 7. Game-script adjustment

The game-script step changes the projected **mix** of passing and rushing yards based on the team's expected margin. It preserves the team's combined projected yardage.

In the current implementation:

1. A positive team margin means the team is expected to lead.
2. A negative team margin means the team is expected to trail.
3. The margin is divided by 21 and capped between -1 and +1.
4. The resulting scale is multiplied by total projected yards and the sensitivity setting to calculate a yardage shift.
5. A leading team is nudged toward rushing; a trailing team is nudged toward passing.
6. The adjusted passing and rushing values are constrained so neither becomes negative and their sum remains the original total.

The implemented relationship is:

`margin_scale = clamp(team_projected_margin ÷ 21, -1, 1)`

`shift = total_base × sensitivity × margin_scale`

`adjusted_passing = clamp(baseline_passing − shift, 0, total_base)`

`adjusted_rushing = total_base − adjusted_passing`

The default sensitivity is 0.08 (8%). The code allows values from 0 through 0.20 (20%).

### Small example

Suppose a team's baseline projection is 280 passing yards and 160 rushing yards:

- Baseline total: 440 yards
- Expected margin: +10 (team expected to lead)
- Sensitivity: 8%
- Margin scale: 10 ÷ 21, or about 0.476
- Shift: 440 × 0.08 × 0.476, or about 16.8 yards

The adjustment moves approximately 16.8 yards from passing to rushing:

- Adjusted passing: about 263.2 yards
- Adjusted rushing: about 176.8 yards
- Adjusted total: 440 yards

This is a **heuristic**—a transparent rule of thumb. The sensitivity is not yet fitted or validated against play-by-play data. It should not be mistaken for a proven causal relationship between leading and rushing volume.

## 8. What the model currently does not include

The current yardage projection does not independently account for:

- Injuries or quarterback availability.
- Weather.
- Automatic sportsbook lines or market movement.
- Pace-based changes to yardage opportunity; pace and play-volume metrics are currently context only.
- A play-by-play simulation of possessions and game states.
- A validated probability distribution or confidence interval around each projection.

The manually entered game total is used to display an implied score; it does not independently change the yardage projection.

## 9. How we will judge whether it works

A projection that looks plausible is not necessarily an accurate projection. We need to save predictions **before games** and compare them with actual results afterward.

The planned validation layer will include:

- **Mean Absolute Error (MAE):** the average size of the projection miss, ignoring whether it was high or low.
- **Root Mean Squared Error (RMSE):** a measure that penalizes larger misses more heavily.
- **Bias:** whether projections tend to be too high or too low.
- **Sample size:** how many completed predictions support each reported metric.

We should evaluate passing, rushing, and total yardage separately. We should also distinguish projection accuracy from betting value: a model can estimate yards reasonably well and still fail to identify a valuable wager if the market line and price are already efficient.

## 10. Quick glossary

| Term | Meaning |
|---|---|
| Offensive average | Team's average yards produced per game |
| Yards allowed | Opponent's average yards conceded per game |
| Benchmark | Reference value used to scale the formula |
| Baseline projection | Projection before the game-script redistribution |
| Game script | Expected game state, represented here by projected margin |
| Sensitivity | How strongly the game-script rule shifts the passing/rushing mix |
| Heuristic | A practical rule that has not yet been established as a validated predictive relationship |
| MAE | Average absolute difference between projection and actual result |
| RMSE | Error metric that gives extra weight to larger misses |
| Bias | Directional tendency to overproject or underproject |

---

## 11. The explanation to remember

The current yardage model starts with what an offense usually produces, combines that with what the opponent usually allows, and scales the result using a national benchmark. It does this separately for passing and rushing, then adds the two projections. A simple game-script rule can redistribute some yards between those categories without changing the total.

The important caveat: **a clear formula is not automatically an accurate formula.** We must test its predictions against real outcomes before making stronger claims about its reliability.
