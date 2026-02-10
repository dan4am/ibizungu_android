from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LegacyComparableCard:
    """
    Comparator compatible with the desktop (pygame) implementation.

    This mirrors `Carte.__lt__` from `main.py` so existing CPU heuristics from
    `local_game_manager.py` behave the same once ported.
    """

    nombre: int
    signe: str
    yatotse: bool
    quand_elle_a_ete_jouee: int = 0  # 0 = not played | 1..n = played order in trick

    def __lt__(self, other: "LegacyComparableCard") -> bool:
        if not isinstance(other, LegacyComparableCard):
            return NotImplemented

        # Direct port of `main.py` ordering rules.
        if self.yatotse and other.yatotse:
            return self.nombre < other.nombre
        if self.yatotse and not other.yatotse:
            return False
        if not self.yatotse and other.yatotse:
            return True

        if self.signe == other.signe:
            return self.nombre < other.nombre

        if self.quand_elle_a_ete_jouee == 0 and other.quand_elle_a_ete_jouee == 0:
            return self.nombre < other.nombre
        if self.quand_elle_a_ete_jouee == 0 and other.quand_elle_a_ete_jouee != 0:
            # other has already been played
            return True
        if self.quand_elle_a_ete_jouee != 0 and other.quand_elle_a_ete_jouee == 0:
            return False

        # Both already played: compare by play order (mirrors desktop logic).
        return self.quand_elle_a_ete_jouee > other.quand_elle_a_ete_jouee

