from __future__ import annotations

import functools
import math
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import pyray as rl


WIDTH, HEIGHT = 1280, 720  # Everything is laid out for a window of this size, and scaled to fit whatever size the window really is
SUPERSAMPLE = 2  # Each table is drawn at twice the size it's shown at and then halved, which smooths the edges of everything on it
LARGEST_CANVAS = 8192  # Pixels across, as some graphics cards can't hold a bigger picture than this
TABLE_WIDTH = 1000  # The table is on the left, with a panel down the right

# The cards and chips are drawn at one and a half times the size of their pixels. Their pictures are enlarged to three
# times the size when they are loaded and then drawn at half of that, which keeps every pixel the same width.
ZOOM = 1.5
TEXTURE_ZOOM = 3

CARD_WIDTH, CARD_HEIGHT = int(48 * ZOOM), int(64 * ZOOM)
RANKS = "A23456789TJQK"  # The order of the columns in cards.png
SUIT_ROWS = {"h": 0, "d": 1, "s": 2, "c": 3}

# What each colour of chip is worth, and the row and half of chips.png it is in. Each has four pictures, of taller and taller stacks.
CHIPS = [(5000, 2, 1), (1000, 3, 1), (500, 1, 1), (100, 3, 0), (25, 2, 0), (10, 0, 1), (5, 0, 0), (1, 1, 0)]
CHIP_WIDTH, CHIP_HEIGHT = int(32 * ZOOM), int(48 * ZOOM)
CHIP_SPACING = 30

BETS_CENTRE = (500, 323)  # On a table on its own, the bets are on a ring round the middle
BETS = (260, 127)
BETS_SHAPE = (1.6, 0.15)  # Bends the ring of bets into more of a rectangle, which keeps them clear of the players and the board

SPEEDS = [0.5, 1, 2, 4, 8, 16]
NAME_SCROLL_SPEED = 30  # How far a name too long for its space scrolls each second, so that all of it can be read
NAME_SCROLL_PAUSE = 1.5  # Seconds it rests at each end
ANIMATION = 0.35  # Seconds spent moving cards and chips at the start of each thing that happens
HOLDS = {"deal": 0.7, "ante": 0.4, "blind": 0.3, "fold": 0.5, "check": 0.5, "call": 0.6, "raise": 0.8, "return": 0.6, "street": 0.9, "showdown": 1.2, "win": 1.8, "bust": 1.0}

GAP = 8  # Pixels between the tables, and round the edge of the window, when it shows more than one
FOOTER = 40  # With more than one table, the controls are shown once along the bottom of the window, in a strip this tall
TITLE_BAR = 40  # Room above the window for its title bar, which can't be measured until the window is shown
PANEL_WIDTH = 320  # With more than one table, everyone's chips are listed down the right of the window, in a strip this wide

CONTROLS = "SPACE pause    LEFT / RIGHT step    UP / DOWN speed    N next hand    F fullscreen    R restart    ESC quit"


# A table which shares the window has eight places round it, fewer players spread round them, and the players, what they do
# and the line under the table bigger than on a table on its own, so that they can still be read with the table small
PLATE, PILL, SMALL_CHIPS = 1.3, 1.15, 0.45  # How much bigger the name plates, badges and line are, the bets and the pot, and their chips
CARDS_ABOVE = 75  # How far above a player's place their cards start
SEAT_HALF = 90 * PLATE  # Half the width of a player: their plate, or the widest badge, which is cut short to fit
BELOW = 5 + 54 * PLATE  # How far below a player's place their plate ends
BET_HALF = (78, 14 * PILL)  # Half the size of a bet of up to 99,999, with its chips
POT_HALF = 108  # Half the width of a pot of up to 99,999, with its chips
BOARD_HALF = (5 * CARD_WIDTH + 4 * 6) / 2
LOGO_ASPECT = 1628 / 512  # The WAI logo's width over its height
LOGO_WIDTH = 200  # Of the logo printed on a shared table's felt, just under the board
EDGE = 12  # Room left round the edge of a table's picture
AROUND = (2 * (SEAT_HALF + EDGE) + 10, 60 + 14 + EDGE + CARDS_ABOVE + BELOW + 46)  # How much wider and taller a table's picture is than its rail
RAIL_SHAPES = (1.6, 3.0)  # How long a table's rail can be for its width, either way round: never rounder than the usual 1.9 by much, but longer to fill space


@dataclass(frozen=True)
class Layout:
    # Where everything at a table goes, in the units its picture is laid out in
    width: float  # Of the picture
    height: float
    centre: tuple[float, float]  # Of the table
    seats: tuple[float, float]  # How far the players sit from the centre, across and down
    board_y: float
    pot_y: float
    line_y: float  # The line under the table which says what just happened
    logo: tuple[float, float] = (400, 150)  # The top and width of the WAI logo printed on the felt
    plate: float = 1.0
    pill: float = 1.0
    chips: float = 1.0
    label: int = 30  # The size of the table's number in its corner
    shared: bool = False

    def seat(self, seat: int, count: int) -> tuple[float, float]:
        # Seat 0 is at the bottom, and play goes clockwise
        turn = round(seat * 8 / count) % 8 / 8 if self.shared else seat / count
        angle = math.pi / 2 + turn * 2 * math.pi
        return self.centre[0] + self.seats[0] * math.cos(angle), self.centre[1] + self.seats[1] * math.sin(angle)

    def bet_spot(self, seat: int, count: int) -> tuple[float, float]:
        if not self.shared:
            angle = math.pi / 2 + seat * 2 * math.pi / count
            across = math.copysign(abs(math.cos(angle)) ** BETS_SHAPE[0], math.cos(angle))
            down = math.copysign(abs(math.sin(angle)) ** BETS_SHAPE[1], math.sin(angle)) if abs(math.sin(angle)) > 1e-9 else 0.0
            return BETS_CENTRE[0] + BETS[0] * across, BETS_CENTRE[1] + BETS[1] * down

        # Just in front of the player, towards the middle of the table, as near them as it can be without touching them
        x, y = self.seat(seat, count)
        across, down = self.centre[0] - x, self.centre[1] - y
        length = math.hypot(across, down)
        across, down = across / length, down / length
        steps = [(SEAT_HALF + BET_HALF[0] + GAP) / abs(across)] if abs(across) > 1e-6 else []

        if down < -1e-6:
            steps.append((CARDS_ABOVE + BET_HALF[1] + GAP) / -down)
        elif down > 1e-6:
            steps.append((BELOW + BET_HALF[1] + GAP) / down)

        step = min(steps)
        return x + across * step, y + down * step


# A table on its own, with its panel, as it has always been laid out. The pot is just under the board, so the logo is under that.
ALONE = Layout(width=WIDTH, height=HEIGHT, centre=(500, 316), seats=(405, 233), board_y=220, pot_y=376, line_y=636, logo=(400, 150))


def overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    # Whether two boxes, as left, top, right and bottom, touch, or come within two units of each other
    return a[0] < b[2] + 2 and b[0] < a[2] + 2 and a[1] < b[3] + 2 and b[1] < a[3] + 2


@functools.lru_cache(maxsize=256)
def shared_layout(width: int, height: int) -> Layout | None:
    # A shared table laid out to fill a picture of this size, or None if everything can't fit in it without touching. The places
    # are as far apart as the picture allows, each bet is just in front of its player, and then the board and the pot go as
    # near the middle as they can without touching anything else.
    line_y = height - 60
    across, down = width / 2 - SEAT_HALF - EDGE, (line_y - 14 - EDGE - CARDS_ABOVE - BELOW) / 2

    if across <= 0 or down <= 0:
        return None

    layout = Layout(width=width, height=height, centre=(width / 2, EDGE + CARDS_ABOVE + down), seats=(across, down), board_y=0, pot_y=0, line_y=line_y,
                    plate=PLATE, pill=PILL, chips=SMALL_CHIPS, label=36, shared=True)
    cx, cy = layout.centre
    fixed = [(24, 20, 174, 56), (30, line_y, width - 30, line_y + 26)]  # The table's number in its corner, and the line under it
    bets = []

    for place in range(8):
        x, y = layout.seat(place, 8)
        bx, by = layout.bet_spot(place, 8)
        fixed.append((x - SEAT_HALF, y - CARDS_ABOVE, x + SEAT_HALF, y + BELOW))
        bets.append((bx - BET_HALF[0], by - BET_HALF[1], bx + BET_HALF[0], by + BET_HALF[1]))

    taken = fixed + bets
    felt = (cx - across + 15 + GAP, cy - down + 37 + GAP, cx + across - 15 - GAP, cy + down - 33 - GAP)  # Inside the rail
    on_felt = lambda box: felt[0] <= box[0] and felt[1] <= box[1] and box[2] <= felt[2] and box[3] <= felt[3]
    clear = lambda box, boxes: on_felt(box) and not any(overlap(box, other) for other in boxes)

    if any(overlap(box, other) for index, box in enumerate(taken) for other in taken[index + 1:]):
        return None

    # The logo is part of the felt, so bets can lie on it, but nothing else can
    board_at = lambda y: (cx - BOARD_HALF, y, cx + BOARD_HALF, y + CARD_HEIGHT)
    logo_at = lambda y: (cx - LOGO_WIDTH / 2, y + CARD_HEIGHT + 10, cx + LOGO_WIDTH / 2, y + CARD_HEIGHT + 10 + LOGO_WIDTH / LOGO_ASPECT)
    nearest = lambda start: (start + offset * sign for offset in range(0, 300, 2) for sign in (1, -1))
    board = next((y for y in nearest(cy - CARD_HEIGHT / 2 - 40) if clear(board_at(y), taken) and clear(logo_at(y), fixed)), None)

    if board is None:
        return None

    taken += [board_at(board), logo_at(board)]
    pot = next((y for y in nearest(logo_at(board)[3] + GAP + BET_HALF[1]) if clear((cx - POT_HALF, y - BET_HALF[1], cx + POT_HALF, y + BET_HALF[1]), taken)), None)
    return None if pot is None else replace(layout, board_y=board, pot_y=pot, logo=(logo_at(board)[1], LOGO_WIDTH))


def shape(width: float, height: float) -> tuple[int, int]:
    # The biggest picture of a shared table which fits in a space of this size with its rail the usual shape, either long across
    # the space or, turned on its side, long down it, whichever makes it bigger. The writing and cards stay the right way up.
    def fit(long: float, short: float, around_long: float, around_short: float) -> tuple[float, float]:
        rail_long, rail_short = long - around_long, short - around_short
        rail_long = min(rail_long, rail_short * RAIL_SHAPES[1])
        rail_short = min(rail_short, rail_long / RAIL_SHAPES[0])
        return rail_long + around_long, rail_short + around_short

    across = fit(width, height, *AROUND)
    down = fit(height, width, AROUND[1], AROUND[0])[::-1]
    width, height = max(across, down, key=lambda size: size[0] * size[1])
    return round(width), round(height)


def lerp(start: float, end: float, amount: float) -> float:
    return start + (end - start) * amount


def ease(amount: float) -> float:
    amount = max(0.0, min(1.0, amount))
    return 1 - (1 - amount) ** 3


def sprite(x: float, y: float, width: float, height: float) -> rl.Rectangle:
    # A picture's place on its sheet, from half a pixel inside its edges, as smoothing it would otherwise take in a little of the
    # picture next to it, which shows as a faint line along its edge
    return rl.Rectangle(x + 0.5, y + 0.5, width - 1, height - 1)


def rows_of(count: int, rows: int) -> list[int]:
    # How many tables go in each row, as even as they can be, with any fuller rows first
    each, extra = divmod(count, rows)
    return [each + 1] * extra + [each] * (rows - extra)


@functools.lru_cache(maxsize=64)
def best_rows(count: int, width: int, height: int) -> tuple[tuple[int, ...], float]:
    # How many tables go in each row, and how much every table is scaled by, which is the same for all of them so that their
    # writing is all the same size. Every row fills the width, so a row with fewer tables has wider ones, and for each number of
    # rows this finds the biggest scale at which a table of each of those shapes fits everything in.
    def scale(rows: int) -> float:
        tall = (height - GAP * (rows - 1)) / rows
        cells = {((width - GAP * (across - 1)) / across, tall) for across in rows_of(count, rows)}
        fits = lambda scale: all(shared_layout(*shape(wide / scale, tall / scale)) is not None for wide, tall in cells)
        high = min(min(wide / 900, tall / 600) for wide, tall in cells)  # No table smaller than this fits everything in
        low = high / 8

        if high <= 0 or not fits(low):
            return 0.0

        for _ in range(12):
            middle = (low + high) / 2
            low, high = (middle, high) if fits(middle) else (low, middle)

        return low

    rows = max(range(1, count + 1), key=scale)
    return tuple(rows_of(count, rows)), scale(rows)


def tile(count: int, left: int, top: int, width: int, height: int) -> list[tuple[Layout, tuple[int, int, int, int]]]:
    # Where each of count tables goes in a space: how it's laid out, and its x, y, width and height. Each fills its part of its
    # row as far as its shape allows.
    rows, scale = best_rows(count, width, height)
    tall = (height - GAP * (len(rows) - 1)) / len(rows)
    places = []

    for row, across in enumerate(rows if scale > 0 else []):
        wide = (width - GAP * (across - 1)) / across
        layout = shared_layout(*shape(wide / scale, tall / scale))
        table_width, table_height = layout.width * scale, layout.height * scale

        for column in range(across):
            x, y = left + column * (wide + GAP) + (wide - table_width) / 2, top + row * (tall + GAP) + (tall - table_height) / 2
            places.append((layout, (round(x), round(y), round(table_width), round(table_height))))

    return places


class Style:
    # The colours and the ways of drawing text which the window and every table share
    BACKGROUND = rl.Color(18, 18, 18, 255)
    PANEL = rl.Color(28, 28, 27, 255)
    PLATE = rl.Color(40, 40, 38, 255)
    LINE = rl.Color(70, 70, 66, 255)
    FELT = rl.Color(31, 115, 80, 255)
    PRINT = rl.Color(25, 97, 67, 255)  # The logo printed on the felt, in a darker green
    RAIL = rl.Color(59, 42, 32, 255)
    TEXT = rl.Color(255, 255, 255, 255)
    SOFT = rl.Color(195, 194, 183, 255)
    MUTED = rl.Color(137, 135, 129, 255)
    GOLD = rl.Color(244, 196, 48, 255)
    WARNING = rl.Color(250, 178, 25, 255)
    PLAYER_COLOURS = [rl.Color(*colour, 255) for colour in ((57, 135, 229), (217, 89, 38), (25, 158, 112), (201, 133, 0), (213, 81, 129), (0, 131, 0), (144, 133, 233), (230, 103, 103))]

    units = 1.0  # Pixels drawn for each unit of the layout, while drawing

    def font_size(self, size: float) -> float:
        # The nearest size at which each of the pixel font's own pixels is a whole number of pixels drawn, which keeps it crisp,
        # but never more than a tenth bigger, so that it still fits the room it was given
        pixels = size * self.units / 10
        whole = round(pixels) if round(pixels) <= pixels * 1.1 else math.floor(pixels)
        return whole * 10 / self.units if whole >= 1 else size

    def snap(self, at: float) -> float:
        return round(at * self.units) / self.units

    def text_width(self, text: str, size: float) -> float:
        size = self.font_size(size)
        return rl.measure_text_ex(rl.get_font_default(), text, size, size / 10).x

    def write(self, text: str, x: float, y: float, size: float, colour: rl.Color):
        size = self.font_size(size)
        rl.draw_text_ex(rl.get_font_default(), text, rl.Vector2(self.snap(x), self.snap(y)), size, size / 10, colour)  # The same spacing as draw_text

    def draw_text_centred(self, text: str, x: float, y: float, size: float, colour: rl.Color):
        self.write(text, x - self.text_width(text, size) / 2, y, size, colour)

    def draw_text_right(self, text: str, x: float, y: float, size: float, colour: rl.Color):
        self.write(text, x - self.text_width(text, size), y, size, colour)

    def draw_footer(self, left: float, right: float, bottom: float, window: PokerWindow):
        # The controls and the speed, along the bottom of a table shown on its own, or of the window when it shows several
        state = "PAUSED" if window.paused else f"{SPEEDS[window.speed]:g}x"
        self.write(self.fit(window.controls(), 10, right - left - self.text_width(state, 20) - 24), left, bottom - 28, 10, self.MUTED)  # Cut short in a narrow window
        self.draw_text_right(state, right, bottom - 33, 20, self.WARNING if window.paused else self.SOFT)

    def fit(self, text: str, size: float, width: float) -> str:
        text = text.encode("ascii", "replace").decode()

        if self.text_width(text, size) <= width:
            return text

        while text and self.text_width(text + "..", size) > width:
            text = text[:-1]

        return text + ".."

    def wrap(self, text: str, size: float, width: float) -> list[str]:
        lines = [""]

        for word in text.encode("ascii", "replace").decode().split():
            longer = f"{lines[-1]} {word}".strip()

            if self.text_width(longer, size) <= width or not lines[-1]:
                lines[-1] = self.fit(longer, size, width)
            else:
                lines.append(self.fit(word, size, width))

        return lines


class PokerWindow(Style):
    # The window, which shows every table at once. With more than one, they are tiled in a grid, each as big as will fit, with
    # everyone's chips down the right, and the grid is laid out again whenever the window changes size or a table closes. Pressing
    # a table's number shows it on its own instead. The other controls work on every table together.
    def __init__(self, *, tables: dict[int, list[str]], total_hands: int, fullscreen: bool = False, render_fps: int = 60):
        self.total_hands = total_hands
        self.tables: dict[int, TableRenderer] = {}  # In the order of their numbers, which is the order they are tiled in
        self.focus: int | None = None  # The table shown on its own, if one is
        self.standing: dict[str, tuple[int | None, int, int]] = {}  # Each player's chips, their table and the hand those are from
        self.gone: list[str] = []  # The players who have gone out, in the order they went
        self.entrants = 0
        self.speed = 1
        self.paused = False
        self.restart_requested = False

        rl.set_trace_log_level(rl.LOG_NONE)
        size, position = (WIDTH, HEIGHT), None
        measured = not fullscreen and len(tables) > 1

        if measured:
            size, position = self.measure(len(tables))

        retina = rl.FLAG_WINDOW_HIGHDPI if sys.platform == "darwin" else 0  # Every pixel of a Retina screen. Other systems scale the window themselves.
        rl.set_config_flags(rl.FLAG_WINDOW_RESIZABLE | retina)
        rl.init_window(*size, "WAI Poker")

        if not rl.is_window_ready():
            # raylib can't open a window while the screen is locked, or without one, and closing it then would crash
            raise SystemExit("poker: the window couldn't be opened. Is the screen locked?")
        rl.set_window_min_size(WIDTH // 2, HEIGHT // 2)

        if position is not None:
            rl.set_window_position(*position)

        if measured:
            rl.clear_window_state(rl.FLAG_WINDOW_HIDDEN)  # The hidden window opened to measure the screen leaves this flag set

        if fullscreen:
            rl.toggle_borderless_windowed()

        rl.set_target_fps(render_fps)
        self.window_initialized = True

        self.cards = self.load_sprites("cards.png")
        self.chips = self.load_sprites("chips.png")
        self.logo = self.load_logo()
        self.reset(tables)

    @staticmethod
    def measure(count: int) -> tuple[tuple[int, int], tuple[int, int] | None]:
        # With more than one table, the window starts as big as the screen has room for, and the tables fill it.
        # raylib can only measure the screen once a window is open, so a hidden one is opened to do it and then closed.
        # The real window is then opened at the right size, because resizing it afterwards draws into only part of it on some screens.
        # It has to fit in the part of the screen the menu bar, dock or taskbar leave free, as macOS moves a window which doesn't
        # and raylib then crashes trying to put it back.
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
        rl.init_window(WIDTH // 2, HEIGHT // 2, "")

        if not rl.is_window_ready():
            return (WIDTH, HEIGHT), None  # And the real window can't open either, which says why

        try:
            monitor = rl.get_current_monitor()
            if not 0 <= monitor < rl.get_monitor_count():
                return (WIDTH, HEIGHT), None

            get_monitors = getattr(rl, "glfw_get_monitors", None)
            get_workarea = getattr(rl, "glfw_get_monitor_workarea", None)
            if get_monitors is not None and get_workarea is not None:
                monitor_count = rl.ffi.new("int *")
                monitors = get_monitors(monitor_count)
                if monitor < monitor_count[0]:
                    area = [rl.ffi.new("int *") for _ in range(4)]
                    get_workarea(monitors[monitor], *area)
                    left, top, width, height = (value[0] for value in area)
                    if width > 0 and height > TITLE_BAR:
                        return (width, height - TITLE_BAR), (left, top + TITLE_BAR)

            # Raylib builds without GLFW bindings can only report the full monitor size.
            # Leave room for system bars and let the window manager position the window.
            width = rl.get_monitor_width(monitor)
            height = rl.get_monitor_height(monitor)
            if width > 0 and height > 0:
                return (width * 4 // 5, height * 4 // 5), None

            return (WIDTH, HEIGHT), None
        finally:
            rl.close_window()

    def load_sprites(self, name: str) -> rl.Texture:
        image = rl.load_image(str(Path(__file__).parent / "assets" / name))
        rl.image_resize_nn(image, image.width * TEXTURE_ZOOM, image.height * TEXTURE_ZOOM)
        texture = rl.load_texture_from_image(image)
        rl.unload_image(image)
        rl.set_texture_filter(texture, rl.TEXTURE_FILTER_BILINEAR)
        return texture

    @staticmethod
    def load_logo() -> rl.Texture:
        # The WAI logo, which is black, made white so that it can be drawn in any colour. It's drawn much smaller than it is, so
        # it has smaller copies to be smooth.
        image = rl.load_image(str(Path(__file__).parent / "assets" / "logo.png"))
        rl.image_color_invert(image)
        texture = rl.load_texture_from_image(image)
        rl.unload_image(image)
        rl.gen_texture_mipmaps(texture)
        rl.set_texture_filter(texture, rl.TEXTURE_FILTER_TRILINEAR)
        return texture

    # ---- What the game loop calls

    def reset(self, tables: dict[int, list[str]]):
        # Starts again with these tables and the players at each, at the start and when the tournament restarts. Pausing and the
        # speed stay as they were. When there is more than one table, each says which it is, even once it is the last one left.
        for table in self.tables.values():
            table.close()

        labelled = len(tables) > 1
        self.tables = {number: TableRenderer(window=self, number=number, players=players, total_hands=self.total_hands, labelled=labelled) for number, players in sorted(tables.items())}
        self.focus = None
        self.standing = {name: (None, number, 0) for number, table in self.tables.items() for name in table.players}
        self.gone = []
        self.entrants = len(self.standing)

    def is_window_open(self) -> bool:
        return self.window_initialized and not rl.window_should_close()

    def should_restart(self) -> bool:
        if self.restart_requested:
            self.restart_requested = False
            return True

        return False

    def update(self):
        if not self.is_window_open():
            return

        self.handle_keys()

        for table in self.tables.values():
            table.update()

        for number in [number for number, table in self.tables.items() if table.should_close()]:
            self.tables.pop(number).close()  # The tables which are left are laid out again to fill the window

        if self.focus not in self.tables:
            self.focus = None

        self.follow()
        self.draw()

    def follow(self):
        # Keeps up everyone's chips for the standings, as the tables show them. A player moving to another table keeps what they
        # had until they sit down there, and a player with no chips left has gone out. A table which has finished no longer
        # counts, as everyone at it has moved on, and it would otherwise bring back players who have since gone out elsewhere.
        seen: dict[str, tuple[int, int, int]] = {}

        for table in self.tables.values():
            if table.ended():
                continue

            for name, chips, hand in table.settled():
                if name not in seen or hand > seen[name][2]:
                    seen[name] = (chips, table.number, hand)

        self.standing.update(seen)

        for name, (chips, _, _) in self.standing.items():
            if chips == 0 and name not in self.gone:
                self.gone.append(name)
            elif chips != 0 and name in self.gone:  # After stepping back to before they went out
                self.gone.remove(name)

    def controls(self) -> str:
        # The number keys only do something with more than one table
        if len(self.tables) < 2:
            return CONTROLS

        keys = "0 all tables" if self.focus else f"{min(self.tables)}-{max(self.tables)} one table"
        return CONTROLS.replace("    F fullscreen", f"    {keys}    F fullscreen")

    def close(self):
        if self.window_initialized:
            for table in self.tables.values():
                table.close()

            self.tables = {}
            rl.unload_texture(self.cards)
            rl.unload_texture(self.chips)
            rl.unload_texture(self.logo)
            rl.close_window()
            self.window_initialized = False

    def handle_keys(self):
        pressed = lambda key: rl.is_key_pressed(key) or rl.is_key_pressed_repeat(key)
        tables = self.tables.values()

        if rl.is_key_pressed(rl.KEY_F) or rl.is_key_pressed(rl.KEY_F11):
            rl.toggle_borderless_windowed()

        if rl.is_key_pressed(rl.KEY_R):
            self.restart_requested = True

        for number in range(10):
            if rl.is_key_pressed(rl.KEY_ZERO + number) or rl.is_key_pressed(rl.KEY_KP_0 + number):
                # A table's number shows it on its own, with everything it says, and pressing it again, or 0, goes back to them all
                self.focus = number if number in self.tables and number != self.focus and len(self.tables) > 1 else None

        if rl.is_key_pressed(rl.KEY_SPACE):
            self.paused = not self.paused

        if pressed(rl.KEY_UP):
            self.speed = min(self.speed + 1, len(SPEEDS) - 1)

        if pressed(rl.KEY_DOWN):
            self.speed = max(self.speed - 1, 0)

        if not any(table.hands for table in tables):
            return

        if pressed(rl.KEY_RIGHT):
            self.paused = True

            for table in tables:
                table.step_forward()

        if pressed(rl.KEY_LEFT):
            self.paused = True

            for table in tables:
                table.step_backward()

        if rl.is_key_pressed(rl.KEY_N):
            for table in tables:
                table.skip_hand()

    # ---- Drawing

    def draw(self):
        # Each table is drawn onto a canvas of its own, and then the canvases are put in their places in the window: one table on
        # its own with its panel, or several side by side, without their panels, and with everyone's chips down the right
        self.units = rl.get_render_width() / max(1, rl.get_screen_width())  # 2 on a Retina screen
        width, height = rl.get_screen_width(), rl.get_screen_height()
        tables = list(self.tables.values())
        alone = self.tables.get(self.focus) or (tables[0] if len(tables) == 1 else None)

        if alone:
            scale = min(width / WIDTH, height / HEIGHT)
            places = [(alone, ALONE, (int((width - WIDTH * scale) / 2), int((height - HEIGHT * scale) / 2), int(WIDTH * scale), int(HEIGHT * scale)))]
        else:
            places = [(table, *place) for table, place in zip(tables, tile(len(tables), GAP, GAP, width - PANEL_WIDTH - 2 * GAP, height - GAP - FOOTER))]

        for table, layout, (_, _, table_width, table_height) in places:
            table.draw(round(table_width * self.units), round(table_height * self.units), layout)

        rl.begin_drawing()
        rl.clear_background(self.BACKGROUND)

        if alone:
            x, y, table_width, table_height = places[0][2]
            rl.draw_rectangle(x + int(TABLE_WIDTH * table_width / WIDTH), 0, width, height, self.PANEL)  # Carries the panel on to the edges of the window
            alone.show(rl.Rectangle(x, y, table_width, table_height))

        elif tables:
            for table, _, (x, y, table_width, table_height) in places:
                table.show(rl.Rectangle(x, y, table_width, table_height))
                rl.draw_rectangle_lines_ex(rl.Rectangle(x - 1, y - 1, table_width + 2, table_height + 2), 1, self.LINE)

            self.draw_standings(width - PANEL_WIDTH, height)
            self.draw_footer(GAP + 16, width - PANEL_WIDTH - GAP - 16, height, self)

        rl.end_drawing()

    def draw_standings(self, left: int, height: int):
        # Everyone still in, most chips first, and below them who has gone out most recently
        rl.draw_rectangle(left, 0, PANEL_WIDTH, height, self.PANEL)
        rl.draw_line(left, 0, left, height, self.LINE)
        x, right = left + 16, left + PANEL_WIDTH - 16
        playing = sorted((name for name, (chips, _, _) in self.standing.items() if chips != 0), key=lambda name: -(self.standing[name][0] or 0))
        self.write(f"{len(playing)} OF {self.entrants} LEFT", x, 18, 20, self.TEXT)
        playing_tables = [table for table in self.tables.values() if table.hands and not table.finished] or [table for table in self.tables.values() if table.hands]

        if playing_tables:
            hand = min((table.hands[table.hand] for table in playing_tables), key=lambda hand: hand["number"])  # Every table plays each hand together
            self.write(f"HAND {hand['number']}   BLINDS {hand['blinds'][0]}/{hand['blinds'][1]}", x, 46, 20, self.MUTED)

        self.write("PLAYER", x + 38, 84, 10, self.MUTED)
        self.draw_text_right("TABLE", right - 90, 84, 10, self.MUTED)
        self.draw_text_right("CHIPS", right, 84, 10, self.MUTED)
        gone = self.gone[::-1][:4]
        bottom = height - 16 - (36 + 26 * len(gone) if gone else 0)
        rows = max(1, (bottom - 102) // 26)
        listed = playing if len(playing) <= rows else playing[:rows - 1]
        y = 102

        for place, name in enumerate(listed, start=1):
            chips, table, _ = self.standing[name]
            colour = self.GOLD if place == 1 and chips else self.TEXT
            self.draw_text_right(f"{place}", x + 26, y, 20, self.MUTED)
            self.write(self.fit(name, 20, right - x - 162), x + 38, y, 20, colour)
            self.draw_text_right(f"{table}", right - 104, y, 20, self.MUTED)
            self.draw_text_right("-" if chips is None else f"{chips:,}", right, y, 20, colour)
            y += 26

        if len(listed) < len(playing):
            self.write(f"and {len(playing) - len(listed)} more", x + 38, y, 20, self.MUTED)

        if gone:
            y = bottom + 10
            rl.draw_line(left + 16, y, right, y, self.LINE)
            self.write("OUT", x, y + 14, 20, self.MUTED)
            y += 40

            for name in gone:
                self.write(self.fit(name, 20, right - x - 38), x + 38, y, 20, self.SOFT)
                y += 26


class TableRenderer(Style):
    # One table, which is played back and drawn onto a canvas of its own for the window to show
    def __init__(self, *, window: PokerWindow, number: int, players: list[str], total_hands: int, labelled: bool = False):
        self.window = window  # Which has the controls, as they work on every table together, and the pictures of the cards and chips
        self.number = number
        self.label = f"TABLE {number}" if labelled else None
        self.players = self.names(players)  # Who is at the table. Players can come and go between hands, so each hand says who was there.
        self.total_hands = total_hands

        # Everything played so far, and where playback has got to in it
        self.hands: list[dict] = []
        self.hand = 0
        self.frame = 0
        self.clock = 0.0
        self.finished = False
        self.ending: tuple[str | None, list[str], bool, float | None] = (None, [], True, None)  # What to say once the last hand is over
        self.ended_for = 0.0  # Seconds since the last hand finished being shown
        self.step_requested = False
        self.prepared_hand = -1
        self.prepared_units = 0.0
        self.log_lines: list[tuple[int, str, str]] = []
        self.pot_chips: list[dict[int, int]] = []

        self.layout = ALONE
        self.canvas: rl.RenderTexture | None = None  # Made by draw, at the size the table is shown at

    @staticmethod
    def names(players: list[str]) -> list[str]:
        return [name.encode("ascii", "replace").decode() for name in players]  # The font only has ASCII

    # ---- What the window calls

    def needs_hand(self) -> bool:
        # True once everything pushed so far has been shown
        if self.finished:
            return False

        if not self.hands:
            return True

        return self.at_end() and (self.step_requested or (not self.window.paused and self.clock >= self.duration()))

    def push(self, hand: dict):
        self.hands.append(hand)

        if self.step_requested:
            self.step_requested = False
            self.advance()

    def finish(self, title: str | None = None, lines: list[str] = (), hints: bool = True, close_after: float | None = None):
        # There are no more hands to come. Once the last one is over, the title and lines are shown over the table, or who won
        # if there is no title. With close_after, the table leaves the window by itself that many seconds later.
        self.finished = True
        self.ending = (title, list(lines), hints, close_after)

    def should_close(self) -> bool:
        close_after = self.ending[3]
        return close_after is not None and self.ended_for >= close_after

    def update(self):
        if self.hands:
            self.clock += rl.get_frame_time() * SPEEDS[self.window.speed]

            if self.clock >= self.duration():
                if self.window.paused or not self.advance():
                    self.clock = self.duration()

        if self.ended():
            self.ended_for += rl.get_frame_time()

    def close(self):
        if self.canvas is not None:
            rl.unload_render_texture(self.canvas)
            self.canvas = None

    def settled(self) -> list[tuple[str, int, int]]:
        # Everyone's chips at the start of the hand being shown, or at its end once that's shown, as (name, chips, hand number),
        # so that the standings change once a hand rather than with every bet
        if not self.hands:
            return []

        hand = self.hands[self.hand]
        frame = hand["frames"][-1] if self.frame == len(hand["frames"]) - 1 else hand["frames"][0]
        return [(name, chips, hand["number"]) for name, chips in zip(self.names(hand.get("players", self.players)), frame["stacks"])]

    # ---- Playback

    def frames(self) -> list[dict]:
        return self.hands[self.hand]["frames"]

    def duration(self) -> float:
        return ANIMATION + HOLDS[self.frames()[self.frame]["kind"]]

    def ended(self) -> bool:
        return self.finished and (not self.hands or (self.at_end() and self.clock >= self.duration()))

    def at_end(self) -> bool:
        return self.hand == len(self.hands) - 1 and self.frame == len(self.frames()) - 1

    def advance(self) -> bool:
        if self.frame < len(self.frames()) - 1:
            self.frame += 1
        elif self.hand < len(self.hands) - 1:
            self.hand += 1
            self.frame = 0
        else:
            return False

        self.clock = 0.0
        return True

    def step_back(self):
        if self.frame > 0:
            self.frame -= 1
        elif self.hand > 0:
            self.hand -= 1
            self.frame = len(self.frames()) - 1

        self.clock = self.duration()

    # ---- The controls, which the window uses on every table at once

    def step_forward(self):
        if self.hands:
            self.step_requested = not self.advance() and not self.finished

    def step_backward(self):
        if self.hands:
            self.step_requested = False
            self.step_back()

    def skip_hand(self):
        if not self.hands:
            return

        if self.hand < len(self.hands) - 1:
            self.hand += 1
            self.frame = 0
            self.clock = 0.0
        else:
            self.frame = len(self.frames()) - 1
            self.clock = self.duration()
            self.step_requested = self.window.paused and not self.finished

    # ---- Drawing

    def draw(self, width: int, height: int, layout: Layout):
        # The picture is drawn onto a canvas twice the size in pixels that the window shows it at. On its own the table has its
        # panel, and sharing the window it has none, and what matters is bigger.
        self.layout = layout
        alone = not layout.shared
        zoom = min(SUPERSAMPLE, LARGEST_CANVAS / max(width, height, 1))
        size = (max(1, round(width * zoom)), max(1, round(height * zoom)))

        if self.canvas is None or (self.canvas.texture.width, self.canvas.texture.height) != size:
            if self.canvas is not None:
                rl.unload_render_texture(self.canvas)

            self.canvas = rl.load_render_texture(*size)
            rl.set_texture_filter(self.canvas.texture, rl.TEXTURE_FILTER_BILINEAR)

        self.units = size[0] / layout.width
        rl.begin_texture_mode(self.canvas)
        rl.begin_mode_2d(rl.Camera2D(rl.Vector2(0, 0), rl.Vector2(0, 0), 0, self.units))
        rl.clear_background(self.BACKGROUND)
        self.draw_table()

        if self.label:
            self.write(self.label, 24, 20, layout.label, self.SOFT)

        if self.hands:
            hand = self.hands[self.hand]
            now = hand["frames"][self.frame]

            if self.prepared_hand != self.hand or self.prepared_units != self.units:
                self.prepare(hand)

            before = hand["frames"][self.frame - 1] if self.frame > 0 else {**now, "board": 0, "pot": 0, "bets": [0] * len(self.players)}
            moved = min(1.0, self.clock / ANIMATION)

            self.draw_board(hand, before, now, moved)
            self.draw_seats(hand, before, now, moved)
            self.draw_chips(before, now, ease(moved))
            size = 20 * layout.plate
            self.draw_text_centred(self.fit(now["text"], size, self.table_width() - 60), layout.centre[0], layout.line_y, size, self.TEXT)

            if alone:
                self.draw_panel(hand, now)

            if self.ended():
                self.draw_match_over(now)
        else:
            if alone:
                self.draw_panel(None, None)

            if self.ended():
                self.draw_match_over(None)

        if alone:
            self.draw_footer(24, TABLE_WIDTH - 24, HEIGHT, self.window)

        rl.end_mode_2d()
        rl.end_texture_mode()

    def show(self, target: rl.Rectangle):
        # Puts the canvas in its place in the window
        source = rl.Rectangle(0, 0, self.canvas.texture.width, -self.canvas.texture.height)  # Canvases are stored upside down
        rl.draw_texture_pro(self.canvas.texture, source, target, rl.Vector2(0, 0), 0, rl.WHITE)

    def table_width(self) -> float:
        # The table's part of the picture, which is all of it unless the panel is beside it
        return self.layout.centre[0] * 2

    def draw_table(self):
        # The rail runs just inside the players' places
        (cx, cy), (across, down) = self.layout.centre, self.layout.seats
        rail = rl.Rectangle(cx - across + 5, cy - down + 27, 2 * across - 10, 2 * down - 46)
        rl.draw_rectangle_rounded(rail, 1.0, 48, self.RAIL)
        rl.draw_rectangle_rounded(rl.Rectangle(rail.x + 10, rail.y + 10, rail.width - 20, rail.height - 20), 1.0, 48, self.FELT)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(rail.x + 28, rail.y + 28, rail.width - 56, rail.height - 56), 1.0, 48, 2, rl.fade(self.TEXT, 0.07))

        # The WAI logo, printed on the felt under the board, under everything on the table
        logo, (top, width) = self.window.logo, self.layout.logo
        place = rl.Rectangle(cx - width / 2, top, width, width / LOGO_ASPECT)
        rl.draw_texture_pro(logo, rl.Rectangle(0, 0, logo.width, logo.height), place, rl.Vector2(0, 0), 0, self.PRINT)

    def draw_board(self, hand: dict, before: dict, now: dict, moved: float):
        left = self.layout.centre[0] - (5 * CARD_WIDTH + 4 * 6) // 2
        top = self.layout.board_y
        board = hand["board"]

        for index in range(5):
            x = left + index * (CARD_WIDTH + 6)

            if index >= now["board"]:
                rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, top, CARD_WIDTH, CARD_HEIGHT), 0.1, 6, 2, rl.fade(self.TEXT, 0.14))
                continue

            # Cards which have just been dealt drop in one after another
            arrived = ease(moved * 2 - 0.5 * (index - before["board"])) if index >= before["board"] else 1.0

            if arrived > 0:
                self.draw_card(board[index], x, top - 30 * (1 - arrived), 255, arrived)

    def draw_seats(self, hand: dict, before: dict, now: dict, moved: float):
        amount = ease(moved)
        showdown = next((index for index, other in enumerate(hand["frames"]) if other["kind"] == "showdown"), None)
        winners = {seat for other in hand["frames"][:self.frame + 1] for seat in other["winners"]}
        dealing = [seat for seat in range(len(self.players)) if hand["hole_cards"][seat]]

        f = self.layout.plate

        for seat, name in enumerate(self.players):
            x, y = self.layout.seat(seat, len(self.players))
            status = now["status"][seat]
            cards = hand["hole_cards"][seat]
            faded = status in ("folded", "out")

            if cards and status != "out":
                brightness = lerp(110 if before["status"][seat] == "folded" else 255, 110 if status == "folded" else 255, amount)

                for index, code in enumerate(cards):
                    # On the first frame of a hand the cards are dealt out from the middle of the table
                    arrived = ease(moved * 2 - 0.8 * (dealing.index(seat) * 2 + index) / (len(dealing) * 2)) if self.frame == 0 else 1.0
                    target = (x - 63 + index * 54, y - 75)
                    self.draw_card(code, lerp(self.layout.centre[0] - CARD_WIDTH / 2, target[0], arrived), lerp(self.layout.board_y, target[1], arrived), brightness, min(1.0, arrived * 4))

            plate = rl.Rectangle(x - 80 * f, y + 5, 160 * f, 54 * f)
            rl.draw_rectangle_rounded(plate, 0.3, 8, self.PLATE)

            if seat in winners:
                rl.draw_rectangle_rounded_lines_ex(plate, 0.3, 8, 3, self.GOLD)
            elif now["seat"] == seat:
                rl.draw_rectangle_rounded_lines_ex(plate, 0.3, 8, 2, self.TEXT)
            else:
                rl.draw_rectangle_rounded_lines_ex(plate, 0.3, 8, 1, self.LINE)

            # The dealer button and the blinds are marked in the corner of the plate
            marks = 150 * f

            if cards and seat == hand["button"]:
                rl.draw_circle(int(plate.x + 142 * f), int(plate.y + 16 * f), 9 * f, self.TEXT)
                self.draw_text_centred("D", plate.x + 143 * f, plate.y + 12 * f, 10 * f, self.BACKGROUND)
                marks -= 24 * f

            blind = "SB" if seat == hand["small_blind"] else "BB" if seat == hand["big_blind"] else ""

            if cards and blind:
                self.draw_text_right(blind, plate.x + marks, plate.y + 12 * f, 10 * f, self.MUTED)
                marks -= 20 * f

            rl.draw_circle(int(plate.x + 15 * f), int(plate.y + 16 * f), 5 * f, rl.fade(self.PLAYER_COLOURS[seat], 0.4 if faded else 1.0))
            self.draw_name(name, plate.x + 27 * f, plate.y + 7 * f, marks - 31 * f, 20 * f, self.MUTED if faded else self.TEXT)

            chips = round(lerp(before["stacks"][seat], now["stacks"][seat], amount))
            self.write(f"{chips:,}", plate.x + 12 * f, plate.y + 30 * f, 20 * f, self.MUTED if faded else self.SOFT)

            # A badge over the bottom of their cards says what this player last did, or what they showed down.
            # It pops up brightly as they do it, and then stays there dimmed until the next round of betting.
            did = {"out": "Out", "all in": "All in", "folded": "Fold"}.get(status, "")
            fresh = raised = problem = False

            if seat in now["winners"] and showdown is None:
                did, fresh = "Wins", True

            elif showdown is not None and self.frame >= showdown and hand["ranks"][seat] and status != "out":
                did = hand["ranks"][seat]

            else:
                for index in range(self.frame, -1, -1):
                    other = hand["frames"][index]

                    if other["kind"] in ("street", "showdown"):
                        break

                    if other["seat"] == seat and other["label"]:
                        if status == "in" or index == self.frame:
                            did, fresh, raised, problem = other["label"], index == self.frame, other["kind"] == "raise", bool(other["problem"])

                        break

            if did:
                self.draw_badge(did, x, y - 10, bright=fresh, gold=raised and fresh or seat in winners, muted=faded, warned=problem, arrived=amount if fresh else 1.0)

    def prepare(self, hand: dict):
        # Works out the lines of the log for a hand, and which chips are in the pot after each thing that happens in it
        self.prepared_hand = self.hand
        self.prepared_units = self.units  # As the log is wrapped to fit, and sizes are rounded for the size the table is drawn at
        self.players = self.names(hand.get("players", self.players))
        self.log_lines = []
        self.pot_chips = []

        chips: dict[int, int] = {}
        bets = [0] * len(self.players)
        held = 0

        for index, frame in enumerate(hand["frames"]):
            self.log_lines += [(index, frame["kind"], line) for line in self.wrap(frame["text"], 20, WIDTH - TABLE_WIDTH - 32)]

            if frame["problem"]:
                self.log_lines += [(index, "problem", line) for line in self.wrap(f"! Default action used: {frame['problem']}", 10, WIDTH - TABLE_WIDTH - 32)]

            if frame["kind"] == "ante":
                for was, left in zip(hand["frames"][index - 1]["stacks"], frame["stacks"]):
                    for kind, count in self.chips_for(was - left):
                        chips[kind] = chips.get(kind, 0) + count

            elif frame["kind"] == "win":
                # Whoever wins takes their share of every kind of chip
                left = self.held(frame)
                chips = {kind: -(-count * left // held) for kind, count in chips.items()} if left else {}
            else:
                # The pot keeps the same chips which were bet into it, so that they can be followed across the table
                for seat, (was, bet) in enumerate(zip(bets, frame["bets"])):
                    if bet < was and not (frame["kind"] == "return" and frame["seat"] == seat):
                        for kind, count in self.chips_for(was - bet):
                            chips[kind] = chips.get(kind, 0) + count

            bets = frame["bets"]
            held = self.held(frame)
            self.pot_chips.append(dict(chips))

    def held(self, frame: dict) -> int:
        # The chips in the middle of the table, which doesn't count the bets still in front of the players
        return frame["pot"] - sum(frame["bets"])

    def draw_chips(self, before: dict, now: dict, amount: float):
        # Each player's bet is ringed in their colour, the same as the dot on their plate, so that it's clear whose it is
        seats = len(self.players)
        pot = (self.layout.centre[0], self.layout.pot_y)
        winner = self.layout.seat(now["winners"][0], seats) if now["kind"] == "win" else None

        for seat in range(seats):
            was, bet = before["bets"][seat], now["bets"][seat]
            home = self.layout.seat(seat, seats)
            spot = self.layout.bet_spot(seat, seats)

            if bet > was:
                # Chips slide out from the player to join their bet. The number counts up, but the chips are the final ones from the start.
                x, y = (lerp(home[0], spot[0], amount), lerp(home[1], spot[1], amount)) if was == 0 else spot
                self.draw_pill(f"{round(lerp(was, bet, amount)):,}", x, y, min(1.0, amount * 3) if was == 0 else 1.0, self.chips_for(bet), seat)

            elif bet > 0:
                self.draw_pill(f"{bet:,}", spot[0], spot[1], 1.0, self.chips_for(bet), seat)

            if bet < was and amount < 1:
                # Chips which nobody called go back to the player. The rest are pushed into the pot, or straight to the winner if the hand is over.
                target = home if now["kind"] == "return" and now["seat"] == seat else winner or pot
                self.draw_pill(f"{was - bet:,}", lerp(spot[0], target[0], amount), lerp(spot[1], target[1], amount), 1 - amount ** 3, self.chips_for(was - bet), seat)

        if now["kind"] == "ante" and amount < 1:
            for seat in range(seats):
                home = self.layout.seat(seat, seats)
                paid = before["stacks"][seat] - now["stacks"][seat]

                if paid > 0:
                    self.draw_pill(f"{paid:,}", lerp(home[0], pot[0], amount), lerp(home[1], pot[1], amount), 1 - amount ** 3, self.chips_for(paid), seat)

        # Chips on their way to the pot only join it once they get there, and chips which have been won leave it straight away
        pot_before = self.pot_chips[self.frame - 1] if self.frame > 0 else {}
        pot_now = self.pot_chips[self.frame]
        settled = amount >= 1 or now["kind"] == "win"
        in_pot = pot_now if settled else pot_before
        value = self.held(now) if settled else self.held(before)

        if value > 0 or in_pot:
            self.draw_pill(f"Pot {value:,}", pot[0], pot[1], 1.0, sorted(in_pot.items()))

        if now["kind"] == "win" and amount < 1:
            leaving = {kind: count - pot_now.get(kind, 0) for kind, count in pot_before.items() if count > pot_now.get(kind, 0)}

            for seat in now["winners"] if leaving else []:
                home = self.layout.seat(seat, seats)
                share = sorted((kind, max(1, count // len(now["winners"]))) for kind, count in leaving.items())
                self.draw_pill(f"+{now['stacks'][seat] - before['stacks'][seat]:,}", lerp(pot[0], home[0], amount), lerp(pot[1], home[1], amount), 1 - amount ** 3, share, seat)

    def draw_panel(self, hand: dict | None, now: dict | None):
        left, right = TABLE_WIDTH + 16, WIDTH - 16
        rl.draw_rectangle(TABLE_WIDTH, 0, WIDTH - TABLE_WIDTH, HEIGHT, self.PANEL)
        rl.draw_line(TABLE_WIDTH, 0, TABLE_WIDTH, HEIGHT, self.LINE)

        self.write("CHIPS", left, 16, 10, self.MUTED)
        y = 34

        for seat, name in enumerate(self.players):
            chips = now["stacks"][seat] if now else None
            colour = self.MUTED if chips == 0 else self.TEXT
            rl.draw_circle(left + 5, y + 9, 5, rl.fade(self.PLAYER_COLOURS[seat], 0.4 if chips == 0 else 1.0))
            self.draw_name(name, left + 18, y, 150, 20, colour)

            if chips is not None:
                self.draw_text_right(f"{chips:,}", right, y, 20, colour)

            y += 24

        if hand is None:
            return

        y += 14
        self.write(f"HAND {hand['number']}" + (f" OF {self.total_hands}" if self.total_hands else ""), left, y, 10, self.MUTED)
        self.draw_text_right(f"BLINDS {hand['blinds'][0]}/{hand['blinds'][1]}" + (f"   ANTE {hand['ante']}" if hand["ante"] else ""), right, y, 10, self.MUTED)
        y += 18

        # The newest lines stay in view, and older ones scroll off the top
        shown = [line for line in self.log_lines if line[0] <= self.frame]
        heights = [14 if kind == "problem" else 22 for _, kind, _ in shown]

        while sum(heights) > HEIGHT - 16 - y:
            oldest = shown[0][0]

            while shown[0][0] == oldest:
                shown.pop(0)
                heights.pop(0)

        for (index, kind, line), height in zip(shown, heights):
            if kind == "problem":
                self.write(line, left, y, 10, self.WARNING)
            else:
                self.write(line, left, y, 20, self.TEXT if index == self.frame else self.MUTED if kind in ("street", "showdown", "deal") else self.SOFT)

            y += height

    def draw_match_over(self, now: dict | None):
        width, middle = self.table_width(), self.layout.centre[0]
        rl.draw_rectangle(0, 0, int(width), int(self.layout.height), rl.Color(0, 0, 0, 170))
        title, lines, hints, _ = self.ending

        if title is None and now is None:
            title = "MATCH OVER"
        elif title is None:
            most = max(now["stacks"])
            leaders = [name for name, chips in zip(self.players, now["stacks"]) if chips == most]
            title = "MATCH OVER"
            lines = [f"{leaders[0]} wins with {most:,} chips" if len(leaders) == 1 else f"{' and '.join(leaders)} tie on {most:,} chips"]

        self.draw_text_centred(title, middle, self.layout.centre[1] - 76, 60, self.TEXT)
        y = self.layout.centre[1] + 4

        for index, line in enumerate(lines):
            size = 30 if index == 0 else 20
            self.draw_text_centred(self.fit(line, size, width - 80), middle, y, size, self.GOLD if index == 0 else self.SOFT)
            y += size + 10

        if hints:
            self.draw_text_centred("Press R to restart", middle, y + 20, 20, self.TEXT)
            self.draw_text_centred("Press ESC to quit", middle, y + 50, 20, self.SOFT)

    # ---- Helpers

    def draw_card(self, code: str, x: float, y: float, brightness: float, opacity: float):
        source = sprite(48 * TEXTURE_ZOOM * RANKS.index(code[0]), 64 * TEXTURE_ZOOM * SUIT_ROWS[code[1]], 48 * TEXTURE_ZOOM, 64 * TEXTURE_ZOOM)
        tint = rl.Color(int(brightness), int(brightness), int(brightness), int(255 * opacity))
        rl.draw_texture_pro(self.window.cards, source, rl.Rectangle(round(x), round(y), CARD_WIDTH, CARD_HEIGHT), rl.Vector2(0, 0), 0, tint)

    def chips_for(self, amount: int) -> list[tuple[int, int]]:
        # The chips which are shown for an amount: its two biggest kinds of chip, as their place in CHIPS and how many of them
        kinds = []

        for kind, (value, _, _) in enumerate(CHIPS):
            count, amount = divmod(amount, value)

            if count:
                kinds.append((kind, count))

        return kinds[:2]

    def draw_pill(self, text: str, x: float, y: float, opacity: float, chips: list[tuple[int, int]] = (), owner: int | None = None):
        # A number on a dark background, with chips stacked up to the left of it, ringed in the colour of the player whose it is.
        # The more chips of a kind, the taller its stack.
        f, scale = self.layout.pill, self.layout.chips
        chips_width = (CHIP_WIDTH + CHIP_SPACING * (len(chips) - 1) + 4) * scale if chips else 0
        text_width = self.text_width(text, 20 * f) + 16 * f
        left = int(x - (chips_width + text_width) / 2)

        for index, (kind, count) in enumerate(chips):
            _, row, half = CHIPS[kind]
            height = 0 if count == 1 else 1 if count <= 3 else 2 if count <= 7 else 3
            source = sprite(48 * TEXTURE_ZOOM * (4 * half + height), 48 * TEXTURE_ZOOM * row, 32 * TEXTURE_ZOOM, 48 * TEXTURE_ZOOM)
            place = rl.Rectangle(left + CHIP_SPACING * scale * index, int(y + 14 * f) + 2 - CHIP_HEIGHT * scale, CHIP_WIDTH * scale, CHIP_HEIGHT * scale)
            rl.draw_texture_pro(self.window.chips, source, place, rl.Vector2(0, 0), 0, rl.fade(self.TEXT, opacity))

        box = rl.Rectangle(left + chips_width, int(y - 14 * f), text_width, 28 * f)
        rl.draw_rectangle_rounded(box, 1.0, 12, rl.Color(0, 0, 0, int(105 * opacity)))

        if owner is not None:
            rl.draw_rectangle_rounded_lines_ex(box, 1.0, 12, 2 * f, rl.fade(self.PLAYER_COLOURS[owner], opacity))

        self.write(text, left + chips_width + 8 * f, y - 9 * f, 20 * f, rl.fade(self.TEXT, opacity))

    def draw_badge(self, text: str, x: float, y: float, *, bright: bool, gold: bool, muted: bool, warned: bool, arrived: float):
        f = self.layout.plate

        if self.layout.shared:
            text = self.fit(text, 20 * f, 160 * f)  # No wider than the plate, so that it can't reach the players beside

        width = self.text_width(text, 20 * f) + 20 * f
        box = rl.Rectangle(int(x - width / 2), int(y - 13 * f + 12 * f * (1 - arrived)), width, 26 * f)

        if gold or bright:
            rl.draw_rectangle_rounded(box, 0.5, 8, rl.fade(self.GOLD if gold else self.TEXT, arrived))
        else:
            rl.draw_rectangle_rounded(box, 0.5, 8, rl.Color(0, 0, 0, 200))

        if warned:
            rl.draw_rectangle_rounded_lines_ex(box, 0.5, 8, 2, rl.fade(self.WARNING, arrived))  # The player's AI went wrong, and this was played for it

        colour = self.BACKGROUND if gold or bright else self.MUTED if muted else self.TEXT
        self.write(text, box.x + 10 * f, box.y + 4 * f, 20 * f, rl.fade(colour, arrived))

    def draw_name(self, name: str, x: float, y: float, width: float, size: float, colour: rl.Color):
        # A name which is too long for its space scrolls through it and back, resting at each end
        overflow = self.text_width(name, size) - width

        if overflow <= 0:
            self.write(name, x, y, size, colour)
            return

        travel = overflow / NAME_SCROLL_SPEED
        moment = rl.get_time() % (2 * (NAME_SCROLL_PAUSE + travel))

        if moment < NAME_SCROLL_PAUSE + travel:
            shift = overflow * max(0.0, moment - NAME_SCROLL_PAUSE) / travel  # Resting at the start, then scrolling to the end
        else:
            shift = overflow * (1 - max(0.0, moment - 2 * NAME_SCROLL_PAUSE - travel) / travel)  # Resting at the end, then scrolling back

        # Only the name's space is drawn in. Clipping is measured in the canvas's own pixels, which the zoom doesn't apply to.
        rl.begin_scissor_mode(int(x * self.units), int((y - 2) * self.units), int(width * self.units), int((size + 4) * self.units))
        self.write(name, x - shift, y, size, colour)
        rl.end_scissor_mode()
