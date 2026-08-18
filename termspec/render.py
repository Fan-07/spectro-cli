"""Curses-based terminal renderer.

Draws vertical bars (Unicode block elements, for sub-character-cell
resolution) colored via a 256-color ANSI gradient keyed to magnitude,
similar in spirit to Cava/Cmatrix-style visualizers.
"""
from __future__ import annotations

import curses
import time
from typing import Callable, Optional

import numpy as np

# Eighths-of-a-block, for smooth sub-cell bar heights.
SUB_BLOCKS = " ▁▂▃▄▅▆▇█"

# 256-color ramp: deep blue -> cyan -> green -> yellow -> red (loud).
COLOR_RAMP = [
    17, 18, 19, 20, 21, 27, 33, 39, 45, 51,
    50, 49, 48, 47, 46, 82, 118, 154, 190,
    226, 220, 214, 208, 202, 196,
]

FRAME_INTERVAL = 1 / 60


def _init_colors() -> None:
    curses.start_color()
    curses.use_default_colors()
    for i, color in enumerate(COLOR_RAMP):
        curses.init_pair(i + 1, color, -1)


def _color_pair_for(value: float) -> int:
    idx = int(value * (len(COLOR_RAMP) - 1))
    idx = max(0, min(idx, len(COLOR_RAMP) - 1))
    return curses.color_pair(idx + 1)


def run(
    stdscr,
    get_frame: Callable[[int], Optional[np.ndarray]],
    is_finished: Callable[[], bool],
    fmin: int,
    fmax: int,
    filename: str,
) -> None:
    curses.curs_set(0)
    stdscr.nodelay(True)
    if curses.has_colors():
        _init_colors()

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
        stdscr.addnstr(0, 0, title.center(width), max(0, width - 1), curses.A_BOLD)

        bar_area_h = height - 2
        if last_frame is not None and bar_area_h > 0:
            for col, magnitude in enumerate(last_frame):
                col_height = float(magnitude) * bar_area_h
                full_blocks = int(col_height)
                remainder = col_height - full_blocks
                attr = _color_pair_for(magnitude) if curses.has_colors() else curses.A_NORMAL

                for row in range(full_blocks):
                    y = height - 2 - row
                    if 1 <= y < height - 1:
                        try:
                            stdscr.addstr(y, col + 1, "\u2588", attr)
                        except curses.error:
                            pass
                if remainder > 0.05 and full_blocks < bar_area_h:
                    y = height - 2 - full_blocks
                    char = SUB_BLOCKS[int(remainder * (len(SUB_BLOCKS) - 1))]
                    if 1 <= y < height - 1:
                        try:
                            stdscr.addstr(y, col + 1, char, attr)
                        except curses.error:
                            pass

        stdscr.refresh()

        if is_finished():
            stdscr.addnstr(height - 1, 0, " Playback finished - press any key to exit ".center(width),
                            max(0, width - 1), curses.A_DIM)
            stdscr.refresh()
            stdscr.nodelay(False)
            stdscr.getch()
            return

        time.sleep(FRAME_INTERVAL)
