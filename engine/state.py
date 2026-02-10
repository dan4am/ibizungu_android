from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from engine.cards import Card
from engine.cards import Suit


PlayerId = Literal[1, 2, 3, 4]


@dataclass(slots=True)
class GameState:
    current_player: PlayerId = 1
    table: list[Card] = field(default_factory=list)
    hands: dict[PlayerId, list[Card]] = field(
        default_factory=lambda: {1: [], 2: [], 3: [], 4: []}
    )
    deck: list[Card] = field(default_factory=list)
    trump_suit: Suit | None = None
    atout_card: Card | None = None

    def play_card(self, player: PlayerId, card_index: int) -> Card:
        if player != self.current_player:
            raise ValueError("Not this player's turn")
        hand = self.hands[player]
        if not (0 <= card_index < len(hand)):
            raise IndexError("Invalid card index")
        card = hand.pop(card_index)
        self.table.append(card)
        return card

    def clear_table(self) -> None:
        self.table.clear()

    def deal_to(self, player: PlayerId, count: int) -> list[Card]:
        if count <= 0:
            return []
        if len(self.deck) < count:
            count = len(self.deck)
        dealt = self.deck[:count]
        del self.deck[:count]
        self.hands[player].extend(dealt)
        return dealt

