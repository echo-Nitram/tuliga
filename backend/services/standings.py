"""Tabla de posiciones configurable por torneo."""
from __future__ import annotations

from typing import Dict, Iterable, List

DEFAULT_RULES = {
    "points_win": 3,
    "points_draw": 1,
    "points_loss": 0,
    "tiebreakers": ["points", "goal_difference", "goals_for"],
}
ALLOWED = {"points", "goal_difference", "goals_for", "goals_against", "wins"}


def build_standings(team_ids: Iterable[int], results: Iterable[dict], rules: dict | None = None) -> List[Dict]:
    cfg = {**DEFAULT_RULES, **(rules or {})}
    tiebreakers = [t for t in cfg["tiebreakers"] if t in ALLOWED] or DEFAULT_RULES["tiebreakers"]
    table: Dict[int, Dict] = {
        t: {"team_id": t, "played": 0, "wins": 0, "draws": 0, "losses": 0,
            "goals_for": 0, "goals_against": 0, "points": 0}
        for t in team_ids
    }
    for r in results:
        h, a, hg, ag = r["home"], r["away"], r["home_goals"], r["away_goals"]
        if h not in table or a not in table:
            continue
        for team, gf, ga in ((h, hg, ag), (a, ag, hg)):
            row = table[team]
            row["played"] += 1
            row["goals_for"] += gf
            row["goals_against"] += ga
            if gf > ga:
                row["wins"] += 1
                row["points"] += cfg["points_win"]
            elif gf == ga:
                row["draws"] += 1
                row["points"] += cfg["points_draw"]
            else:
                row["losses"] += 1
                row["points"] += cfg["points_loss"]
    rows = list(table.values())
    for row in rows:
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
    rows.sort(key=lambda r: tuple(-r[k] if k != "goals_against" else r[k] for k in tiebreakers) + (r["team_id"],))
    for i, row in enumerate(rows, 1):
        row["position"] = i
    return rows
