import curses
import time
import math
import argparse

DIGIT_MATRIX = {
    '0': [[1,1,1],
          [1,0,1],
          [1,0,1],
          [1,0,1],
          [1,1,1]],
    '1': [[0,0,1],
          [0,1,1],
          [0,0,1],
          [0,0,1],
          [0,0,1]],
    '2': [[1,1,1],
          [0,0,1],
          [1,1,1],
          [1,0,0],
          [1,1,1]],
    '3': [[1,1,1],
          [0,0,1],
          [1,1,1],
          [0,0,1],
          [1,1,1]],
    '4': [[1,0,1],
          [1,0,1],
          [1,1,1],
          [0,0,1],
          [0,0,1]],
    '5': [[1,1,1],
          [1,0,0],
          [1,1,1],
          [0,0,1],
          [1,1,1]],
    '6': [[1,1,1],
          [1,0,0],
          [1,1,1],
          [1,0,1],
          [1,1,1]],
    '7': [[1,1,1],
          [0,0,1],
          [0,0,1],
          [0,0,1],
          [0,0,1]],
    '8': [[1,1,1],
          [1,0,1],
          [1,1,1],
          [1,0,1],
          [1,1,1]],
    '9': [[1,1,1],
          [1,0,1],
          [1,1,1],
          [0,0,1],
          [1,1,1]],
    ':': [[0,0,0],
          [0,1,0],
          [0,0,0],
          [0,1,0],
          [0,0,0]],
}
MATRIX_ROWS = 5
MATRIX_COLS = 3

COLOR_MAP = {
    'white': curses.COLOR_WHITE,
    'red': curses.COLOR_RED,
    'green': curses.COLOR_GREEN,
    'yellow': curses.COLOR_YELLOW,
    'blue': curses.COLOR_BLUE,
    'magenta': curses.COLOR_MAGENTA,
    'cyan': curses.COLOR_CYAN,
}

# terminal characters are roughly twice as tall as they are wide, so
# anything circular needs its x-radius stretched by this factor or it
# renders as a flattened egg instead of a circle. Tuned to 2.3 (a touch
# past the "true circle" value of 2.0) for a slightly wider face.
ASPECT = 2.3

MODES = ['24', '12', 'analog']


def build_digit_dims(scale):
    cell_w = scale * 2
    cell_h = scale
    digit_w = MATRIX_COLS * cell_w
    digit_h = MATRIX_ROWS * cell_h
    return cell_w, cell_h, digit_w, digit_h


def draw_digit(stdscr, ch, top, left, cell_w, cell_h, block_char, attr, max_y, max_x):
    matrix = DIGIT_MATRIX.get(ch)
    if matrix is None:
        return
    line = block_char * cell_w
    for r in range(MATRIX_ROWS):
        for c in range(MATRIX_COLS):
            if not matrix[r][c]:
                continue
            y0 = top + r * cell_h
            x0 = left + c * cell_w
            for dy in range(cell_h):
                y = y0 + dy
                if 0 <= y < max_y and 0 <= x0 < max_x:
                    try:
                        stdscr.addstr(y, x0, line[: max(0, max_x - x0)], attr)
                    except curses.error:
                        pass


def polar_point(cy, cx, radius_y, angle_deg):
    """Point on an ellipse stretched by ASPECT to look circular in a terminal.
    angle_deg=0 is straight up (12 o'clock), increasing clockwise."""
    angle_rad = math.radians(angle_deg - 90)
    x = cx + int(round(radius_y * ASPECT * math.cos(angle_rad)))
    y = cy + int(round(radius_y * math.sin(angle_rad)))
    return y, x


def draw_line(stdscr, y0, x0, y1, x1, ch, attr, max_y, max_x):
    """Standard Bresenham line, used for the clock hands."""
    dy = abs(y1 - y0)
    dx = abs(x1 - x0)
    sy = 1 if y0 < y1 else -1
    sx = 1 if x0 < x1 else -1
    err = dx - dy
    y, x = y0, x0
    while True:
        if 0 <= y < max_y and 0 <= x < max_x:
            try:
                stdscr.addch(y, x, ch, attr)
            except curses.error:
                pass
        if y == y1 and x == x1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy


def safe_addstr(stdscr, y, x, text, attr, max_y, max_x):
    """addstr that refuses an out-of-bounds write instead of silently
    dropping the whole string (this is what was eating the 12/3/6/9
    numerals near the edges of the face)."""
    if y < 0 or y >= max_y:
        return
    if x < 0 or x + len(text) > max_x:
        return
    try:
        stdscr.addstr(y, x, text, attr)
    except curses.error:
        pass


def setup_attr(stdscr, args):
    curses.curs_set(0)
    curses.use_default_colors()
    stdscr.nodelay(True)
    stdscr.timeout(1000)

    attr = curses.A_NORMAL
    if args.color != 'none':
        curses.start_color()
        curses.init_pair(1, COLOR_MAP[args.color], -1)
        attr = curses.color_pair(1)
    if args.bold:
        attr |= curses.A_BOLD
    return attr


def render_digital(stdscr, args, twelve, attr, rows, cols):
    cell_w, cell_h, digit_w, digit_h = build_digit_dims(args.scale)
    spacing = cell_w  # one blank cell between characters

    if twelve:
        hour = time.strftime("%-I")
        now = f"{hour}:{time.strftime("%M:%S")}"
        suffix = time.strftime("%p")
    else:
        now = time.strftime("%H:%M:%S")
        suffix = ""

    date_str = time.strftime("%Y-%m-%d") if args.date else ""

    total_w = digit_w * len(now) + spacing * (len(now) - 1)
    if suffix:
        total_w += spacing + len(suffix)  # room for plain-text AM/PM

    start_x = max(0, (cols - total_w) // 2)
    extra_lines = 1 if date_str else 0
    start_y = max(0, (rows - digit_h - extra_lines) // 2)

    x = start_x
    for ch in now:
        draw_digit(stdscr, ch, start_y, x, cell_w, cell_h, "█", attr, rows, cols)
        x += digit_w + spacing

    if suffix:
        y = start_y + digit_h - 1  # near the bottom row instead of dead center
        safe_addstr(stdscr, y, x, suffix, attr, rows, cols)

    if date_str:
        dy = start_y + digit_h + 1
        dx = max(0, (cols - len(date_str)) // 2)
        safe_addstr(stdscr, dy, dx, date_str, attr, rows, cols)


def render_analog(stdscr, args, attr, rows, cols):
    now = time.localtime()
    date_str = time.strftime("%Y-%m-%d") if args.date else ""

    margin = 2
    extra = 2 if date_str else 0
    avail_rows = max(6, rows - margin * 2 - extra)
    avail_cols = max(6, cols - margin * 2)
    radius_y = max(3, int(min(avail_rows // 2, avail_cols // (2 * ASPECT)) * args.scale))

    cy = rows // 2 - (1 if date_str else 0)
    cx = cols // 2

    # face outline
    for deg in range(0, 360, 2):
        y, x = polar_point(cy, cx, radius_y, deg)
        if 0 <= y < rows and 0 <= x < cols:
            try:
                stdscr.addch(y, x, '.', attr)
            except curses.error:
                pass

    # tick marks at all 12 hour positions
    for h in range(12):
        deg = h * 30
        y, x = polar_point(cy, cx, radius_y, deg)
        if 0 <= y < rows and 0 <= x < cols:
            try:
                stdscr.addch(y, x, '+', attr | curses.A_BOLD)
            except curses.error:
                pass

    sec = now.tm_sec
    minute = now.tm_min
    hour = now.tm_hour % 12

    sec_angle = sec * 6
    min_angle = minute * 6 + sec * 0.1
    hour_angle = hour * 30 + minute * 0.5

    hy, hx = polar_point(cy, cx, radius_y * 0.5, hour_angle)
    my, mx = polar_point(cy, cx, radius_y * 0.8, min_angle)
    sy, sx = polar_point(cy, cx, radius_y * 0.9, sec_angle)

    draw_line(stdscr, cy, cx, hy, hx, '#', attr | curses.A_BOLD, rows, cols)
    draw_line(stdscr, cy, cx, my, mx, '#', attr, rows, cols)
    draw_line(stdscr, cy, cx, sy, sx, '*', attr, rows, cols)

    # numerals drawn LAST so the hands can never black them out, and
    # placed one cell past the ring so they don't fight the tick marks
    for label, deg in (('12', 0), ('3', 90), ('6', 180), ('9', 270)):
        y, x = polar_point(cy, cx, radius_y + 1, deg)
        lx = x - len(label) // 2
        safe_addstr(stdscr, y, lx, label, attr, rows, cols)

    try:
        stdscr.addch(cy, cx, 'o', attr | curses.A_BOLD)
    except curses.error:
        pass

    if date_str:
        dy = cy + radius_y + 2
        dx = max(0, (cols - len(date_str)) // 2)
        safe_addstr(stdscr, dy, dx, date_str, attr, rows, cols)


def draw_clock(stdscr, args):
    attr = setup_attr(stdscr, args)

    if args.analog:
        mode_index = MODES.index('analog')
    elif args.twelve:
        mode_index = MODES.index('12')
    else:
        mode_index = MODES.index('24')

    hint = "q: quit   m: switch mode (24h / 12h / analog)"

    while True:
        mode = MODES[mode_index]
        rows, cols = stdscr.getmaxyx()
        stdscr.erase()

        if mode == 'analog':
            render_analog(stdscr, args, attr, rows, cols)
        else:
            render_digital(stdscr, args, twelve=(mode == '12'), attr=attr, rows=rows, cols=cols)

        if rows > 1 and cols > 0:
            safe_addstr(stdscr, rows - 1, 0, hint[:cols], curses.A_DIM, rows, cols)

        stdscr.refresh()

        key = stdscr.getch()
        if key in (ord('q'), ord('Q')):
            break
        elif key in (ord('m'), ord('M')):
            mode_index = (mode_index + 1) % len(MODES)
        # KEY_RESIZE and anything else just falls through and
        # triggers a recompute next loop


def parse_args():
    p = argparse.ArgumentParser(description="A tty-clock style terminal clock.")
    p.add_argument('-s', '--scale', type=int, default=1,
                    help='Size multiplier (default: 1)')
    p.add_argument('-c', '--color', choices=['none', *COLOR_MAP.keys()],
                    default='none', help='Digit/hand color (default: none)')
    p.add_argument('-b', '--bold', action='store_true', help='Bold digits/hands')
    p.add_argument('--12', dest='twelve', action='store_true',
                    help='Start in 12-hour mode with AM/PM')
    p.add_argument('--date', action='store_true', help='Show date below clock')
    p.add_argument('-a', '--analog', action='store_true',
                    help='Start in analog mode')
    return p.parse_args()


def main():
    args = parse_args()
    curses.wrapper(draw_clock, args)


if __name__ == "__main__":
    main()
