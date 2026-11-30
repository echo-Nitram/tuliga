"""Generación de partidos por tipo de etapa (funciones puras, sin base de datos)."""
from __future__ import annotations

from typing import List, Optional, Tuple

from ..core.fixtures import FixtureGenerator

Pair = Tuple[Optional[int], Optional[int]]


def league_rounds(team_ids: List[int], legs: int = 1) -> List[List[Pair]]:
    """Todos contra todos. ``legs=2`` agrega la vuelta con localías invertidas."""
    first = FixtureGenerator.generate_round_robin(list(team_ids))
    rounds = [list(r) for r in first]
    for leg in range(2, max(legs, 1) + 1):
        for r in first:
            rounds.append([(a, b) if leg % 2 else (b, a) for a, b in r])
    return rounds


def split_groups(team_ids: List[int], groups: int) -> List[List[int]]:
    """Reparto en serpiente según el orden de siembra (orden de inscripción)."""
    if groups < 1 or groups > len(team_ids):
        raise ValueError("Cantidad de grupos inválida")
    buckets: List[List[int]] = [[] for _ in range(groups)]
    for i, tid in enumerate(team_ids):
        row, col = divmod(i, groups)
        buckets[col if row % 2 == 0 else groups - 1 - col].append(tid)
    return buckets


def knockout_bracket(team_ids: List[int]) -> List[List[Pair]]:
    """Cuadro de eliminación directa. ``None`` = lugar libre (bye) o ganador por definir.

    El mejor sembrado enfrenta al peor; los byes quedan para los mejores sembrados.
    """
    n = len(team_ids)
    if n < 2:
        return []
    size = 1
    while size < n:
        size *= 2
    seeds: List[Optional[int]] = list(team_ids) + [None] * (size - n)
    order = [0]
    while len(order) < size:
        m = len(order) * 2
        order = [x for i in order for x in (i, m - 1 - i)]
    placed = [seeds[i] for i in order]
    rounds: List[List[Pair]] = [[(placed[i], placed[i + 1]) for i in range(0, size, 2)]]
    while len(rounds[-1]) > 1:
        rounds.append([(None, None)] * (len(rounds[-1]) // 2))
    return rounds
