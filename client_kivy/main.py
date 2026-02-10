from __future__ import annotations

import traceback
from pathlib import Path
import random

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import PopMatrix, PushMatrix, Rotate
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.resources import resource_add_path
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from engine.ai import choose_card_index
from engine.cards import Card
from engine.deck import make_deck_with_trump
from engine.rules import trick_winner
from engine.state import GameState


REPO_ROOT = Path(__file__).resolve().parents[1]
resource_add_path(str(REPO_ROOT))


class Table(Widget):
    pass


class CardWidget(Image):
    def __init__(self, card: Card, *, face_down: bool = False, **kwargs):
        super().__init__(**kwargs)
        self.card = card
        self.allow_stretch = True
        self.keep_ratio = True
        # Kivy `Image` defaults to `size_hint=(1, 1)` which makes it fill the parent.
        # Explicitly opt out so `size` is respected.
        self.size_hint = (None, None)
        self.size = (dp(72), dp(72) * (132 / 86))
        self.source = "PNG/black_back.png" if face_down else card.to_asset_path()


class RotatedImage(Image):
    def __init__(self, *, angle: float = 0, **kwargs):
        super().__init__(**kwargs)
        self.allow_stretch = True
        self.keep_ratio = True
        self.size_hint = (None, None)
        with self.canvas.before:
            PushMatrix()
            self._rotation = Rotate(angle=angle, origin=self.center)
        with self.canvas.after:
            PopMatrix()
        self.bind(pos=self._update_rotation_origin, size=self._update_rotation_origin)

    def _update_rotation_origin(self, *_):
        self._rotation.origin = self.center


class Panel(FloatLayout):
    def __init__(self, *, bg_rgba=(0, 0, 0, 0.65), **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*bg_rgba)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync_bg, size=self._sync_bg)

    def _sync_bg(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size


class PanelBox(BoxLayout):
    def __init__(self, *, bg_rgba=(0.05, 0.05, 0.05, 0.92), **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*bg_rgba)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync_bg, size=self._sync_bg)

    def _sync_bg(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size


class IbizunguKivyApp(App):
    def build(self):
        Window.clearcolor = (0, 0, 0, 1)

        self._root = FloatLayout()
        self._active_view: str = "menu"  # menu | game | end
        self._last_mode: str | None = None
        self._next_start_player: int | None = None  # continuity while app runs
        self._points_won = {1: 0, 2: 0}

        self._background = Image(
            source="PNG/ibizungu/Tapis.png",
            allow_stretch=True,
            keep_ratio=False,
            size_hint=(None, None),
            size=Window.size,
            pos=(0, 0),
        )
        # Only mount this during gameplay; startup should be a plain black screen.

        self._atout_card: Card | None = None
        self._state: GameState | None = None

        self._score_label: Label | None = None
        self._banner_label: Label | None = None
        self._atout_image: RotatedImage | None = None
        self._deck_back_widgets: list[Image] = []
        self._winner_icon: Image | None = None
        self._p1_widgets: list[CardWidget] = []
        self._p2_widgets: list[CardWidget] = []
        self._table_widgets: list[CardWidget] = []
        self._players_in_trick: list[int] = []
        self._last_trick_winner: int | None = None

        self._menu_container = self._build_menu()
        self._end_overlay = self._build_end_overlay()

        Window.bind(size=lambda *_: self._layout())
        self._show_menu()
        self._layout()
        return self._root

    def _card_dimensions(self) -> tuple[float, float]:
        """
        Responsive sizing for portrait phone screens.
        Target: show 4 cards across the width with mild overlap if needed.
        """
        margin = dp(12)
        usable_w = max(dp(240), Window.width - 2 * margin)
        # 4.4 gives a little room for spacing; clamp to a sensible range.
        card_w = usable_w / 4.4
        card_w = max(dp(52), min(dp(84), card_w))
        card_h = card_w * (132 / 86)
        return card_w, card_h

    def _layout(self):
        # Background (when mounted) always fills the window.
        if getattr(self, "_background", None) is not None and self._background.parent is not None:
            self._background.size = Window.size
            self._background.pos = (0, 0)
        if self._active_view == "game":
            self._layout_game()
        else:
            self._layout_menu_end()

    def _layout_menu_end(self):
        if self._menu_container is not None:
            # When hidden, ensure it doesn't intercept touches.
            if self._active_view == "menu" and not self._menu_container.disabled and self._menu_container.opacity > 0:
                self._menu_container.size = Window.size
                self._menu_container.pos = (0, 0)
            else:
                self._menu_container.size = (0, 0)
                self._menu_container.pos = (-10_000, -10_000)
        if self._end_overlay is not None:
            # When hidden, ensure it doesn't intercept touches.
            if self._active_view == "end" and not self._end_overlay.disabled and self._end_overlay.opacity > 0:
                self._end_overlay.size = Window.size
                self._end_overlay.pos = (0, 0)
                if getattr(self, "_end_card", None) is not None:
                    card_w = min(Window.width * 0.86, dp(360))
                    card_h = min(Window.height * 0.5, dp(260))
                    self._end_card.size = (card_w, card_h)
            else:
                self._end_overlay.size = (0, 0)
                self._end_overlay.pos = (-10_000, -10_000)

    def _build_menu(self) -> Widget:
        container = FloatLayout(size=Window.size, pos=(0, 0))

        title = Label(
            text="Ibizungu",
            size_hint=(None, None),
            size=(dp(260), dp(60)),
            font_size=sp(28),
            bold=True,
        )
        container.add_widget(title)

        menu_box = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=[dp(16), dp(16), dp(16), dp(16)],
            size_hint=(None, None),
            size=(dp(320), dp(320)),
        )

        btn_offline = Button(text="Play offline vs CPU", size_hint=(1, None), height=dp(48))
        btn_random = Button(text="Wait for random opponent (coming soon)", size_hint=(1, None), height=dp(48))
        btn_create = Button(text="Create private online game (coming soon)", size_hint=(1, None), height=dp(48))
        btn_join = Button(text="Join online game (coming soon)", size_hint=(1, None), height=dp(48))

        btn_offline.bind(on_release=lambda *_: self._start_game(mode="offline_cpu"))
        # Placeholders: visible but non-functional for now.
        for b in (btn_random, btn_create, btn_join):
            b.disabled = True
            b.opacity = 0.6

        menu_box.add_widget(btn_offline)
        menu_box.add_widget(btn_random)
        menu_box.add_widget(btn_create)
        menu_box.add_widget(btn_join)

        anchor = AnchorLayout(anchor_x="center", anchor_y="center")
        anchor.add_widget(menu_box)
        container.add_widget(anchor)

        # Title position slightly above menu.
        def layout_title(*_):
            title.pos = ((Window.width - title.width) / 2, Window.height * 0.78)

        Window.bind(size=layout_title)
        layout_title()

        self._root.add_widget(container)
        return container

    def _build_end_overlay(self) -> Widget:
        overlay = Panel(size=(0, 0), pos=(-10_000, -10_000), bg_rgba=(0, 0, 0, 0.72))
        overlay.opacity = 0
        overlay.disabled = True

        card = PanelBox(
            size_hint=(None, None),
            size=(dp(320), dp(240)),
            orientation="vertical",
            padding=[dp(16), dp(16), dp(16), dp(16)],
            spacing=dp(12),
        )
        self._end_card = card
        self._end_label = Label(text="Game over", font_size=sp(20), size_hint=(1, None), height=dp(40))
        self._end_score = Label(text="", font_size=sp(14))

        btn_row = BoxLayout(orientation="horizontal", spacing=dp(12), size_hint=(1, None), height=dp(48))
        btn_replay = Button(text="Replay")
        btn_menu = Button(text="Menu")
        btn_replay.bind(on_release=lambda *_: self._replay())
        btn_menu.bind(on_release=lambda *_: self._back_to_menu())
        btn_row.add_widget(btn_replay)
        btn_row.add_widget(btn_menu)

        card.add_widget(self._end_label)
        card.add_widget(self._end_score)
        card.add_widget(btn_row)

        anchor = AnchorLayout(anchor_x="center", anchor_y="center")
        anchor.add_widget(card)
        overlay.add_widget(anchor)

        return overlay

    def _show_menu(self):
        self._active_view = "menu"
        # Ensure only the menu is mounted so nothing else can intercept touches.
        if self._end_overlay is not None and self._end_overlay.parent is self._root:
            self._root.remove_widget(self._end_overlay)
        # Plain black background on the menu screen.
        if self._background.parent is self._root:
            self._root.remove_widget(self._background)
        if self._menu_container is not None:
            if self._menu_container.parent is None:
                self._root.add_widget(self._menu_container)
            self._menu_container.opacity = 1
            self._menu_container.disabled = False
            self._menu_container.size = Window.size
            self._menu_container.pos = (0, 0)
        if self._end_overlay is not None:
            self._end_overlay.opacity = 0
            self._end_overlay.disabled = True
            self._end_overlay.size = (0, 0)
            self._end_overlay.pos = (-10_000, -10_000)
        self._clear_game_widgets()
        self._layout()

    def _show_end(self, *, title: str):
        self._active_view = "end"
        if self._end_overlay is None:
            return
        # Ensure only the end overlay is mounted so nothing else can intercept touches.
        if self._menu_container is not None and self._menu_container.parent is self._root:
            self._root.remove_widget(self._menu_container)
        if self._end_overlay.parent is None:
            self._root.add_widget(self._end_overlay)
        if self._menu_container is not None:
            self._menu_container.opacity = 0
            self._menu_container.disabled = True
        self._end_label.text = title
        self._end_score.text = f"You: {self._points_won.get(1, 0)}   CPU: {self._points_won.get(2, 0)}"
        self._end_overlay.opacity = 1
        self._end_overlay.disabled = False
        self._end_overlay.size = Window.size
        self._end_overlay.pos = (0, 0)
        self._layout()

    def _replay(self):
        if self._last_mode is None:
            self._show_menu()
            return
        self._start_game(mode=self._last_mode)

    def _back_to_menu(self):
        self._show_menu()

    def _show_banner_message(self, text: str):
        # Menu/end message fallback when the in-game banner does not exist yet.
        if self._banner_label is not None:
            self._show_banner(text)
            return
        label = getattr(self, "_menu_banner", None)
        if label is None:
            label = Label(
                text="",
                size_hint=(None, None),
                size=(dp(340), dp(44)),
                opacity=0,
                font_size=sp(16),
            )
            self._menu_banner = label
            self._root.add_widget(label)
        label.text = text
        label.pos = ((Window.width - label.width) / 2, Window.height * 0.15)
        Animation.cancel_all(label)
        label.opacity = 0
        (Animation(opacity=1, duration=0.15) + Animation(opacity=1, duration=1.0) + Animation(opacity=0, duration=0.25)).start(label)

    def _start_game(self, *, mode: str):
        self._last_mode = mode
        self._active_view = "game"
        # Ensure no overlays exist while playing so the table/cards are clickable.
        if self._menu_container is not None and self._menu_container.parent is self._root:
            self._root.remove_widget(self._menu_container)
        if self._end_overlay is not None and self._end_overlay.parent is self._root:
            self._root.remove_widget(self._end_overlay)
        # Mount table background behind gameplay UI.
        if self._background.parent is None:
            self._root.add_widget(self._background, index=len(self._root.children))
        if self._menu_container is not None:
            self._menu_container.opacity = 0
            self._menu_container.disabled = True
            self._menu_container.size = (0, 0)
            self._menu_container.pos = (-10_000, -10_000)
        if self._end_overlay is not None:
            self._end_overlay.opacity = 0
            self._end_overlay.disabled = True
            self._end_overlay.size = (0, 0)
            self._end_overlay.pos = (-10_000, -10_000)

        self._clear_game_widgets()
        self._init_game_state()
        self._init_game_widgets()
        self._render_hands()
        self._update_deck_stack()
        self._layout_game()
        # If CPU starts, let it play first.
        if self._state is not None and self._state.current_player == 2:
            Clock.schedule_once(lambda *_: self._cpu_turn_if_needed(), 0.35)

    def _init_game_state(self):
        deck, atout_card = make_deck_with_trump(shuffle=True)
        self._atout_card = atout_card
        self._points_won = {1: 0, 2: 0}
        self._players_in_trick.clear()
        self._last_trick_winner = None

        self._state = GameState(deck=deck, trump_suit=atout_card.suit, atout_card=atout_card)
        # Continuity: the last game winner starts and is dealt first.
        if self._next_start_player in (1, 2):
            self._state.current_player = self._next_start_player
        else:
            self._state.current_player = 1 if random.random() < 0.5 else 2

        first = self._state.current_player
        second = 1 if first == 2 else 2
        self._state.deal_to(first, 4)
        self._state.deal_to(second, 4)

    def _init_game_widgets(self):
        # No score / trick-winner text during gameplay: just show a crown near the trick winner.
        self._score_label = None
        self._banner_label = None
        self._winner_icon = Image(
            source="PNG/ibizungu/winner.png",
            allow_stretch=True,
            keep_ratio=True,
            size_hint=(None, None),
            size=(dp(48), dp(48)),
            opacity=0,
        )
        self._root.add_widget(self._winner_icon)

        # Trump card (under the stack).
        self._atout_image = RotatedImage(
            angle=-90,
            source=self._atout_card.to_asset_path(),
            allow_stretch=True,
            keep_ratio=True,
            size_hint=(None, None),
            size=(dp(64), dp(64) * (132 / 86)),
            opacity=0.95,
        )
        self._root.add_widget(self._atout_image)

        self._deck_back_widgets = []
        for _ in range(7):
            w = Image(
                source="PNG/black_back.png",
                allow_stretch=True,
                keep_ratio=True,
                size_hint=(None, None),
                opacity=0.92,
            )
            self._deck_back_widgets.append(w)
            self._root.add_widget(w)

        self._p1_widgets = []
        self._p2_widgets = []
        self._table_widgets = []

    def _clear_game_widgets(self):
        for w in self._table_widgets:
            self._root.remove_widget(w)
        self._table_widgets.clear()
        for w in self._p1_widgets:
            self._root.remove_widget(w)
        self._p1_widgets.clear()
        for w in self._p2_widgets:
            self._root.remove_widget(w)
        self._p2_widgets.clear()
        for w in self._deck_back_widgets:
            self._root.remove_widget(w)
        self._deck_back_widgets.clear()
        if self._winner_icon is not None:
            self._root.remove_widget(self._winner_icon)
            self._winner_icon = None
        if self._atout_image is not None:
            self._root.remove_widget(self._atout_image)
            self._atout_image = None
        if self._score_label is not None:
            self._root.remove_widget(self._score_label)
            self._score_label = None
        if self._banner_label is not None:
            self._root.remove_widget(self._banner_label)
            self._banner_label = None
        self._state = None
        self._atout_card = None

    def _apply_card_sizes(self):
        card_w, card_h = self._card_dimensions()
        for w in [*self._p1_widgets, *self._p2_widgets, *self._table_widgets]:
            w.size = (card_w, card_h)
        deck_w, deck_h = (card_w * 0.78, card_h * 0.78)
        for w in self._deck_back_widgets:
            w.size = (deck_w, deck_h)
        if self._atout_image is not None:
            self._atout_image.size = (deck_w, deck_h)
        if self._winner_icon is not None:
            icon_size = max(dp(28), min(dp(56), card_w * 0.6))
            self._winner_icon.size = (icon_size, icon_size)

    def _render_hands(self):
        if self._state is None:
            return
        for w in self._p1_widgets:
            self._root.remove_widget(w)
        for w in self._p2_widgets:
            self._root.remove_widget(w)
        self._p1_widgets.clear()
        self._p2_widgets.clear()

        for card in self._state.hands[1]:
            w = CardWidget(card=card)
            w.bind(on_touch_down=self._on_card_tap)
            self._p1_widgets.append(w)
            self._root.add_widget(w)

        for card in self._state.hands[2]:
            w = CardWidget(card=card, face_down=True)
            self._p2_widgets.append(w)
            self._root.add_widget(w)

    def _layout_game(self):
        if self._state is None:
            return
        self._apply_card_sizes()

        margin = dp(12)
        spacing = dp(16)
        card_w, card_h = self._card_dimensions()

        def layout_row(widgets: list[CardWidget], y: float):
            if not widgets:
                return
            card_w = widgets[0].width
            max_w = max(dp(200), Window.width - 2 * margin)
            if len(widgets) == 1:
                effective_step = 0
                total_w = card_w
            else:
                # Step is the delta between card X positions (can be < card_w for overlap).
                raw_step = (max_w - card_w) / (len(widgets) - 1)
                min_step = card_w * 0.45
                max_step = card_w + spacing
                effective_step = max(min_step, min(max_step, raw_step))
                total_w = (len(widgets) - 1) * effective_step + card_w
            start_x = (Window.width - total_w) / 2
            for i, w in enumerate(widgets):
                w.pos = (start_x + i * effective_step, y)

        # Bottom: player 1
        p1_y = margin
        layout_row(self._p1_widgets, y=p1_y)
        # Top: player 2
        if self._p2_widgets:
            p2_y = Window.height - self._p2_widgets[0].height - margin
            layout_row(self._p2_widgets, y=p2_y)
        else:
            p2_y = Window.height - card_h - margin

        # Deck + trump: center-right portion of the screen.
        if self._deck_back_widgets and self._atout_image is not None:
            deck_w = self._deck_back_widgets[0].width
            deck_h = self._deck_back_widgets[0].height
            center_y = Window.height * 0.54
            base_x = Window.width - deck_w - margin - dp(10)
            base_y = center_y - deck_h / 2

            dx = dp(2.0)
            dy = dp(2.0)
            for i, w in enumerate(self._deck_back_widgets):
                offset = (len(self._deck_back_widgets) - 1) - i
                w.pos = (base_x - offset * dx, base_y + offset * dy)

            # Trump card sits under the stack (z-axis) and overlaps it slightly so it is partially hidden.
            # Keep the same X as the top deck card for a clean "single pile" look.
            self._atout_image.pos = (base_x, base_y - self._atout_image.height * 0.15)

        # Crown at constant positions near each player's hand.
        if self._winner_icon is not None and self._winner_icon.opacity > 0:
            gap = dp(10)
            if self._last_trick_winner == 1 and self._p1_widgets:
                leftmost_x = min(w.x for w in self._p1_widgets)
                hand_y = self._p1_widgets[0].y
                # On top of the left-most card (P1 is bottom).
                x = leftmost_x
                y = hand_y + self._p1_widgets[0].height + gap
            elif self._last_trick_winner == 2 and self._p2_widgets:
                rightmost_widget = max(self._p2_widgets, key=lambda w: w.x + w.width)
                # Below the right-most card (P2 is top).
                x = (rightmost_widget.x + rightmost_widget.width) - self._winner_icon.width
                y = rightmost_widget.y - self._winner_icon.height - gap
            else:
                x = (Window.width - self._winner_icon.width) / 2
                y = (Window.height - self._winner_icon.height) / 2

            # Keep on screen.
            x = max(gap, min(Window.width - self._winner_icon.width - gap, x))
            y = max(gap, min(Window.height - self._winner_icon.height - gap, y))
            self._winner_icon.pos = (x, y)

    def _update_deck_stack(self):
        if self._state is None or self._atout_image is None:
            return
        remaining = len(self._state.deck)
        if remaining <= 0:
            for w in self._deck_back_widgets:
                w.opacity = 0
            # Atout is the last card in the deck: when deck is empty it is gone.
            self._atout_image.opacity = 0
            return

        # Reduce the visible stack as cards are dealt.
        # The last card is the visible atout; only the remaining "face-down" cards
        # should count toward the stack size.
        non_atout = max(0, remaining - 1)
        # Example: 0 -> 0 backs, 1-4 -> 1 back, 5-8 -> 2 backs, ...
        visible_stack = min(len(self._deck_back_widgets), (non_atout + 3) // 4)
        for i, w in enumerate(self._deck_back_widgets):
            w.opacity = 0.92 if i < visible_stack else 0
        self._atout_image.opacity = 0.95

    def _on_card_tap(self, card_widget: CardWidget, touch):
        if not card_widget.collide_point(*touch.pos):
            return False
        # Only allow human moves for player 1 in this prototype.
        if self._state is None:
            return True
        if self._state.current_player != 1:
            return True
        # Prevent the human from playing multiple cards in the same trick.
        if 1 in self._players_in_trick:
            return True
        if len(self._players_in_trick) >= 2:
            return True
        if card_widget not in self._p1_widgets:
            return True

        index = self._p1_widgets.index(card_widget)
        self._play_card_to_table(player=1, hand_index=index, widget=card_widget)

        # If the human led the trick, let the CPU respond.
        # If the human played second, the trick is complete and will resolve.
        if self._state.current_player == 2 and len(self._players_in_trick) == 1:
            Clock.schedule_once(lambda *_: self._cpu_turn_if_needed(), 0.35)
        return True

    def _play_card_to_table(self, *, player: int, hand_index: int, widget: CardWidget):
        if self._state is None:
            return
        if player in self._players_in_trick or len(self._players_in_trick) >= 2:
            return
        self._state.play_card(player=player, card_index=hand_index)

        if player == 1:
            self._p1_widgets.pop(hand_index)
        else:
            self._p2_widgets.pop(hand_index)

        self._players_in_trick.append(player)
        self._table_widgets.append(widget)

        # Move the widget to the center area (slight x offset per card).
        offset_x = (-widget.width * 0.35 if len(self._table_widgets) == 1 else widget.width * 0.35)
        center_x = (Window.width - widget.width) / 2 + offset_x
        center_y = (Window.height - widget.height) / 2
        Animation.cancel_all(widget)
        Animation(pos=(center_x, center_y), duration=0.25, t="out_quad").start(widget)

        self._layout_game()
        self._state.current_player = 2 if player == 1 else 1

        if len(self._players_in_trick) == 2:
            Clock.schedule_once(lambda *_: self._resolve_trick(), 0.35)

    def _cpu_turn_if_needed(self):
        if self._state is None:
            return
        if self._state.current_player != 2:
            return
        if not self._state.hands[2] or not self._p2_widgets:
            return

        cpu_index = choose_card_index(self._state, 2)
        cpu_widget = self._p2_widgets[cpu_index]
        # Reveal CPU card when it is played.
        cpu_widget.source = cpu_widget.card.to_asset_path()
        self._play_card_to_table(player=2, hand_index=cpu_index, widget=cpu_widget)

    def _resolve_trick(self):
        if self._state is None:
            return
        if len(self._players_in_trick) != 2:
            return
        winner = trick_winner(self._state, players_in_trick=self._players_in_trick)
        self._state.current_player = winner
        self._last_trick_winner = winner
        trick_points = sum(int(card.rank) for card in self._state.table)
        self._points_won[winner] = self._points_won.get(winner, 0) + trick_points
        self._show_winner_crown(winner)

        # Clear the table after a brief pause so players can see what was played.
        Clock.schedule_once(lambda *_: self._clear_table_and_maybe_redeal(), 0.75)

    def _show_winner_crown(self, winner: int):
        if self._winner_icon is None:
            return
        # Persistent crown: stays visible until the next trick winner updates it.
        self._winner_icon.opacity = 1
        self._layout_game()

    def _show_banner(self, text: str):
        if self._banner_label is None:
            self._show_banner_message(text)
            return
        self._banner_label.text = text
        Animation.cancel_all(self._banner_label)
        self._banner_label.opacity = 0
        # Fade in quickly, hold, then fade out.
        (
            Animation(opacity=1, duration=0.15)
            + Animation(opacity=1, duration=0.7)
            + Animation(opacity=0, duration=0.25)
        ).start(self._banner_label)

    def _clear_table_and_maybe_redeal(self):
        if self._state is None:
            return
        for w in self._table_widgets:
            self._root.remove_widget(w)
        self._table_widgets.clear()
        self._players_in_trick.clear()
        self._state.clear_table()

        # Hide atout once the deck is empty (no more draws).
        self._update_deck_stack()

        # After each trick, deal 1 card per player from the top of the deck,
        # starting with the trick winner.
        winner = self._last_trick_winner or self._state.current_player
        deal_order = [winner, 1 if winner == 2 else 2]
        dealt_any = False
        for pid in deal_order:
            if not self._state.deck:
                break
            dealt = self._state.deal_to(pid, 1)
            dealt_any = dealt_any or bool(dealt)

        if dealt_any:
            self._render_hands()
            self._layout_game()
        self._update_deck_stack()

        # End condition: no cards in hands and no deck to draw from.
        if not self._state.deck and not self._state.hands[1] and not self._state.hands[2]:
            p1 = self._points_won.get(1, 0)
            p2 = self._points_won.get(2, 0)
            if p1 > p2:
                self._next_start_player = 1
                title = "You win"
            elif p2 > p1:
                self._next_start_player = 2
                title = "CPU wins"
            else:
                # Tie: keep continuity by letting the last trick winner start, else default to random next time.
                self._next_start_player = self._last_trick_winner
                title = "Draw"
            self._show_end(title=title)
            return

        # If the CPU won the trick (or leads after redeal), let it play next.
        if self._state.current_player == 2:
            Clock.schedule_once(lambda *_: self._cpu_turn_if_needed(), 0.35)


if __name__ == "__main__":
    try:
        print("Starting Ibizungu Kivy client...", flush=True)
        IbizunguKivyApp().run()
    except Exception:
        traceback.print_exc()
        raise
