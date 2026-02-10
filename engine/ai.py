from __future__ import annotations

from engine.legacy_compare import LegacyComparableCard
from engine.state import GameState, PlayerId


def choose_card_index(state: GameState, player: PlayerId) -> int:
    """
    CPU move selection ported from `local_game_manager.py`.

    This intentionally mirrors the desktop heuristics so offline mobile play
    behaves similarly.
    """
    hand = state.hands[player]
    if not hand:
        raise ValueError("Empty hand")

    def to_legacy(card, played_order: int) -> LegacyComparableCard:
        return LegacyComparableCard(
            nombre=int(card.rank),
            signe=card.suit.value,
            yatotse=bool(card.is_trump),
            quand_elle_a_ete_jouee=played_order,
        )

    table_legacy = [to_legacy(c, i + 1) for i, c in enumerate(state.table)]
    hand_legacy = [to_legacy(c, 0) for c in hand]

    card_to_play: LegacyComparableCard | None = None

    if table_legacy:
        strongest = max(table_legacy)

        lesser_cards: dict[str, list[LegacyComparableCard]] = {"intoke": [], "izisanzwe": []}
        stronger_cards: dict[str, list[LegacyComparableCard]] = {"intoke": [], "izisanzwe": []}
        intokes: list[LegacyComparableCard] = []

        for card in hand_legacy:
            if card.yatotse:
                intokes.append(card)
            if card < strongest:
                if card.yatotse:
                    lesser_cards["intoke"].append(card)
                else:
                    lesser_cards["izisanzwe"].append(card)
            else:
                if card.yatotse:
                    stronger_cards["intoke"].append(card)
                else:
                    stronger_cards["izisanzwe"].append(card)

        if strongest.yatotse:
            if strongest.nombre == 10:
                if intokes and max(intokes).nombre == 11:
                    card_to_play = max(intokes)  # kurongora

            if lesser_cards["izisanzwe"]:
                card_to_play = min(lesser_cards["izisanzwe"])
                if card_to_play.nombre >= 10:
                    if intokes:
                        potential = min(intokes)
                        if potential.nombre < 10:
                            card_to_play = potential
            else:
                if lesser_cards["intoke"]:
                    card_to_play = min(lesser_cards["intoke"])
                else:
                    # No lesser cards: play the weakest "strong" trump if possible.
                    if not stronger_cards["intoke"]:
                        card_to_play = min(stronger_cards["izisanzwe"])
                    else:
                        card_to_play = min(stronger_cards["intoke"])

        else:
            if strongest.nombre >= 10:  # amafaranga
                if intokes:
                    card_to_play = min(intokes)
                else:
                    if stronger_cards["izisanzwe"]:
                        card_to_play = max(stronger_cards["izisanzwe"])  # mariage
                    elif lesser_cards["izisanzwe"]:
                        card_to_play = min(lesser_cards["izisanzwe"])
            else:
                if stronger_cards["izisanzwe"]:
                    card_to_play = max(stronger_cards["izisanzwe"])
                else:
                    if lesser_cards["izisanzwe"]:
                        card_to_play = min(lesser_cards["izisanzwe"])
                        if card_to_play.nombre >= 10 and intokes:
                            potential = min(intokes)
                            if potential.nombre < 10:
                                card_to_play = potential
                    elif intokes:
                        card_to_play = min(intokes)

    else:
        # First to play in trick.
        intokes: list[LegacyComparableCard] = []
        for card in hand_legacy:
            if card.yatotse:
                intokes.append(card)

        card_to_play = min(hand_legacy)
        if card_to_play.nombre >= 10 and intokes:
            potential = min(intokes)
            if potential.nombre < 10:
                card_to_play = potential

    if card_to_play is None:
        raise ValueError("CPU could not select a move")

    # Return the index in the real hand corresponding to the chosen legacy card.
    for index, legacy in enumerate(hand_legacy):
        if legacy == card_to_play:
            return index

    raise ValueError("CPU move not found in hand")
