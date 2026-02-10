from __future__ import annotations

from engine.legacy_compare import LegacyComparableCard
from engine.state import GameState, PlayerId


def trick_winner(state: GameState, players_in_trick: list[PlayerId]) -> PlayerId:
    """
    Determine the trick winner using the same ordering rules as the legacy desktop client.

    `players_in_trick` must align with `state.table` order (first played -> last played).
    """
    if len(state.table) != len(players_in_trick) or not state.table:
        raise ValueError("Invalid trick state")

    legacy = []
    for i, card in enumerate(state.table):
        legacy.append(
            LegacyComparableCard(
                nombre=int(card.rank),
                signe=card.suit.value,
                yatotse=bool(card.is_trump),
                quand_elle_a_ete_jouee=i + 1,
            )
        )

    strongest = max(legacy)
    winner_index = legacy.index(strongest)
    return players_in_trick[winner_index]

