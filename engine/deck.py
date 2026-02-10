from __future__ import annotations

import random

from engine.cards import Card, Rank, Suit


def make_standard_deck(*, shuffle: bool = True) -> list[Card]:
    """
    Ibizungu uses 24 cards in this codebase: 6, Q, J, K, 7, A across 4 suits.

    Trump ("yatotse") is handled elsewhere; we default to non-trump here.
    """
    deck: list[Card] = []
    for suit in Suit:
        for rank in (Rank.BWANA, Rank.BIBI, Rank.WAYINE, Rank.WATATU, Rank.WAPILI, Rank.INGANDA):
            deck.append(Card(rank=rank, suit=suit, is_trump=False))
    if shuffle:
        random.shuffle(deck)
    return deck


def make_deck_with_trump(*, shuffle: bool = True) -> tuple[list[Card], Card]:
    """
    Create a shuffled deck and choose the trump ("atout") card/suit.

    This follows the legacy algorithm:
    - Take cards from the bottom of the deck until the card is not a 7 or an Ace.
    - Put all taken cards back "under" the deck so they are dealt last.

    In this engine, dealing is from the start of the list (`deck[:count]`), so
    we implement "under the deck" by appending the taken cards to the end.
    """
    deck = make_standard_deck(shuffle=shuffle)
    forbidden_atout_ranks = {Rank.BIBI, Rank.BWANA}  # 7 and Ace

    # Legacy behavior (adapted to this engine's "deal from start of list"):
    # pop from the bottom until we find an allowed atout, and push all popped
    # cards to the end so they are dealt last, with the atout being the very
    # last card in the deck.
    taken: list[Card] = []
    while True:
        if not deck:
            raise ValueError("Deck exhausted while selecting atout")
        card = deck.pop()  # bottom of deck
        if card.rank in forbidden_atout_ranks:
            taken.append(card)
            continue
        atout = card
        break

    taken.append(atout)
    deck.extend(taken)

    trump_suit = atout.suit
    marked_deck = [Card(rank=c.rank, suit=c.suit, is_trump=(c.suit == trump_suit)) for c in deck]
    return marked_deck, marked_deck[-1]
