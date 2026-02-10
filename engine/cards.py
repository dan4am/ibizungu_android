from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Suit(str, Enum):
    SONGO = "Songo"
    MUTIMA = "Mutima"
    KIYEMBE = "Kiyembe"
    BUSHIRIYE = "Bushiriye"


class Rank(int, Enum):
    INGANDA = 0  # 6
    WAPILI = 2  # Q
    WATATU = 3  # J
    WAYINE = 4  # K
    BIBI = 10  # 7
    BWANA = 11  # A


@dataclass(frozen=True, slots=True)
class Card:
    rank: Rank
    suit: Suit
    is_trump: bool = False  # "yatotse" in the desktop code

    def __str__(self) -> str:
        rank_str = {
            Rank.INGANDA: "6",
            Rank.WAPILI: "Q",
            Rank.WATATU: "J",
            Rank.WAYINE: "K",
            Rank.BIBI: "7",
            Rank.BWANA: "A",
        }[self.rank]
        suit_str = {
            Suit.MUTIMA: "Mu",
            Suit.SONGO: "So",
            Suit.KIYEMBE: "Ki",
            Suit.BUSHIRIYE: "Bu",
        }[self.suit]
        return f"{rank_str} {suit_str}"

    def to_asset_path(self) -> str:
        # Matches existing asset naming under PNG/ibizungu/
        return f"PNG/ibizungu/{int(self.rank)}_{self.suit.value.lower()}.png"

