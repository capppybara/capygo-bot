"""Base class and shared helpers for menu chores (run by auto-menu / auto-daily).

The menu is a drawer that slides in from the left when you tap the list icon under
the profile picture (home screen, top-left). Since 2026-12-03 it lists Transfer
Server, Backpack, Mail, Tasks, Black Market, Ranking, Friends, Video, then Log In
(cut off behind the X bar at the bottom until the list is scrolled) and Settings.
The list scrolls 137px at most: one drag shows Mail to Settings, Log In at y 745.
Before that, Transfer Server wasn't there and every item
sat one row (~80px) higher, so items are found by their labels, not tapped at
fixed spots. It's the base for menu chores: each starts with the drawer open,
opens its item, and comes back to the drawer again.

Scrolling (tested live 2026-12-03): press, hold 0.5s, then drag (user). A drag
that moves at once can open the row it starts on instead (it opened Friends, and
the Black Market, nothing bought). The wheel does nothing. So the drags start on
rows that only open a screen if that happens (Friends / Log In going down, Tasks
/ Ranking going up, never Transfer Server or Black Market), and a drag that left
the drawer stops the chore.
"""

from __future__ import annotations

from ..geometry import Rel, RelRect
from ..perception import ocr_lines
from ..task import Context
from .daily import ScreenTask, _crop, go_screen, wait

MENU_BTN = Rel(0.162, 0.167)                    # list icon under the profile picture
DRAWER = RelRect(0.10, 0.20, 0.38, 0.70)        # the item labels (x 64-308, y 190-856)
DRAWER_BOTTOM = 0.86    # a label lower than this is behind the X bar at the bottom
ITEM_X = 0.28           # tap an item on its label
# The items' labels, lower case. Two of them in view = the drawer is open.
NAMES = ("transfer server", "backpack", "mail", "tasks", "black market", "ranking",
         "friends", "video", "log in", "settings")
# Finger up, lower items show: starts on Friends (top) / Log In (scrolled).
SHOW_LOWER = (Rel(ITEM_X, 0.75), Rel(ITEM_X, 0.45))
# Finger down, upper items show: starts on Tasks (top) / Ranking (scrolled).
SHOW_UPPER = (Rel(ITEM_X, 0.52), Rel(ITEM_X, 0.82))
DRAG_HOLD = 0.5         # user: press, hold, then drag
DRAGS = (None, SHOW_LOWER, SHOW_UPPER)  # one drag reaches either end


def drawer_items(frame) -> dict[str, float]:
    """The drawer's items in view: {label: its y (window-relative)}."""
    h, w = frame.shape[:2]
    _, y0, _, _ = DRAWER.to_pixels(w, h)
    found: dict[str, float] = {}
    for text, _, cy in ocr_lines(_crop(frame, DRAWER)):
        line = text.lower().replace(" ", "")
        for name in NAMES:
            if name.replace(" ", "") in line:
                found.setdefault(name, (y0 + cy) / h)
    return found


def on_menu(frame) -> bool:
    """The menu drawer is open: two of its item labels read."""
    return len(drawer_items(frame)) >= 2


def go_menu(ctx: Context) -> bool:
    """Get to the open menu drawer from anywhere (see go_screen)."""
    return go_screen(ctx, "the menu", on_menu, MENU_BTN)


class MenuTask(ScreenTask):
    """A menu chore: run_daily starts with the menu drawer open and returns True
    once it's back there."""
    go_base = staticmethod(go_menu)

    def open_item(self, ctx: Context, item: str) -> bool:
        """Tap one of the drawer's items (a NAMES label), found by its label and
        scrolling the list when it's out of view or behind the X bar."""
        if ctx.dry_run:
            return self.tap(ctx, Rel(ITEM_X, 0.5), item.title())
        if not on_menu(ctx.frame()):
            ctx.log.warning("%s: the menu isn't open", self.name)
            return False
        for drag in DRAGS:
            if drag:
                ctx.log.info("%s: %s isn't in view -> scroll the menu", self.name,
                             item.title())
                ctx.drag_rel(*drag, hold=DRAG_HOLD)
                if wait(ctx, 1.0):
                    return False
                if not on_menu(ctx.frame()):
                    ctx.log.warning("%s: the drag opened something instead of "
                                    "scrolling the menu", self.name)
                    return False
            y = drawer_items(ctx.frame()).get(item)
            if y is not None and y <= DRAWER_BOTTOM:
                return self.tap(ctx, Rel(ITEM_X, y), item.title())
        ctx.log.warning("%s: no %s on the menu", self.name, item.title())
        return False
