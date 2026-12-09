from __future__ import annotations

import curses
import time
from typing import Callable, Optional

import numpy as np

SUB_BLOCKS = " ▁▂▃▄▅▆▇█"
FULL_BLOCK = "█"
_SUB_ARRAY = np.array(list(SUB_BLOCKS))

# 256-color gradient: blue -> cyan -> green -> yellow -> red.
COLOR_RAMP = [
    17, 18, 19, 20, 21, 27, 33, 39, 45, 51,
    50, 49, 48, 47, 46, 82, 118, 154, 190,
    226, 220, 214, 208, 202, 196,
]
# Fallback for terminals with only the basic 8 colors.
BASIC_RAMP = [
    curses.COLOR_BLUE, curses.COLOR_CYAN, curses.COLOR_GREEN,
    curses.COLOR_YELLOW, curses.COLOR_RED,
]

FRAME_INTERVAL = 1 / 60


def _init_colors() -> list[int]:
    """Set up color pairs and return one curses attribute per ramp step.

    Returns an empty list if the terminal has no color support.
    """
    if not curses.has_colors():
        return []
    try:
        curses.start_color()
    except curses.error:
        return []

    background = -1
    try:
        curses.use_default_colors()
    except curses.error:
        background = curses.COLOR_BLACK

    ramp = COLOR_RAMP if curses.COLORS >= 256 else BASIC_RAMP
    max_pairs = curses.COLOR_PAIRS - 1  # pair 0 is reserved
    ramp = ramp[:max_pairs]

    attrs: list[int] = []
    for i, color in enumerate(ramp):
        try:
            curses.init_pair(i + 1, color, background)
        except curses.error:
            break
        attrs.append(curses.color_pair(i + 1))
    return attrs


def _draw_bars(stdscr, frame: np.ndarray, height: int, color_attrs: list[int]) -> None:
    bar_area_h = height - 2
    if bar_area_h <= 0 or frame.size == 0:
        return

    col_heights = frame.astype(np.float64) * bar_area_h
    full = col_heights.astype(int)
    sub_idx = ((col_heights - full) * (len(SUB_BLOCKS) - 1)).astype(int)
    sub_chars = _SUB_ARRAY[sub_idx]

    if color_attrs:
        cidx = np.clip((frame * (len(color_attrs) - 1)).astype(int), 0, len(color_attrs) - 1)
    else:
        cidx = np.zeros(frame.size, dtype=int)
        color_attrs = [curses.A_NORMAL]

    top_row = min(bar_area_h, int(full.max()) + 1)
    n = frame.size
    for row in range(top_row):
        y = height - 2 - row
        chars = np.where(full > row, FULL_BLOCK, np.where(full == row, sub_chars, " "))

        # Write runs of adjacent non-empty cells that share a color in one call.
        start = 0
        while start < n:
            if chars[start] == " ":
                start += 1
                continue
            color = cidx[start]
            end = start + 1
            while end < n and chars[end] != " " and cidx[end] == color:
                end += 1
            try:
                stdscr.addstr(y, start + 1, "".join(chars[start:end]), color_attrs[color])
            except curses.error:
                pass
            start = end


def run(
    stdscr,
    get_frame: Callable[[int], Optional[np.ndarray]],
    is_finished: Callable[[], bool],
    fmin: int,
    fmax: int,
    filename: str,
) -> None:
    try:
        curses.curs_set(0)
    except curses.error:
        pass  # some terminals can't hide the cursor
    stdscr.nodelay(True)
    color_attrs = _init_colors()

    last_frame: Optional[np.ndarray] = None

    while True:
        key = stdscr.getch()
        if key in (ord("q"), ord("Q"), 27):  # q / Q / Esc
            return

        height, width = stdscr.getmaxyx()
        n_bands = max(1, width - 2)
        frame = get_frame(n_bands)
        if frame is not None:
            last_frame = frame

        stdscr.erase()
        title = f" {filename}  |  {fmin} Hz - {fmax} Hz  |  q to quit "
        try:
            stdscr.addnstr(0, 0, title.center(width), max(0, width - 1), curses.A_BOLD)
        except curses.error:
            pass

        if last_frame is not None and last_frame.size == n_bands:
            _draw_bars(stdscr, last_frame, height, color_attrs)

        stdscr.refresh()

        if is_finished():
            try:
                stdscr.addnstr(height - 1, 0, " Playback finished - press any key to exit ".center(width),
                               max(0, width - 1), curses.A_DIM)
            except curses.error:
                pass
            stdscr.refresh()
            stdscr.nodelay(False)
            stdscr.getch()
            return

        time.sleep(FRAME_INTERVAL)
