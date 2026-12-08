"""2x4 Unicode Braille throughput chart and compact history sparklines."""

from __future__ import annotations

from .theme import RESET, Theme

# Standard Unicode Braille dot offsets for (dx in {0, 1}, dy in {0..3})
_DOT_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)
_SPARK_BLOCKS = "▁▂▃▄▅▆▇█"


def _resample(values: list[float], target_len: int) -> list[float]:
    if not values or target_len <= 0:
        return []
    if len(values) == 1:
        return [values[0]] * target_len
    if len(values) == target_len:
        return list(values)
    out: list[float] = []
    n = len(values)
    for i in range(target_len):
        pos = (i * (n - 1)) / max(1, target_len - 1)
        lo = int(pos)
        hi = min(n - 1, lo + 1)
        frac = pos - lo
        out.append(values[lo] * (1.0 - frac) + values[hi] * frac)
    return out


def render_braille_chart(
    download_series: list[float],
    upload_series: list[float],
    width_cols: int,
    height_rows: int,
    theme: Theme,
    peak_hint: float = 0.0,
) -> list[str]:
    """Render dual-series throughput curves into `height_rows` ANSI strings."""
    cols = max(12, width_cols)
    rows = max(3, height_rows)
    px_w = cols * 2
    px_h = rows * 4

    all_vals = [v for v in (download_series + upload_series) if v > 0]
    y_max = max(all_vals + [peak_hint, 10.0])
    # Nice rounded ceiling for clean Y-axis scale
    if y_max <= 25:
        y_max = float(((int(y_max) // 5) + 1) * 5)
    elif y_max <= 100:
        y_max = float(((int(y_max) // 20) + 1) * 20)
    elif y_max <= 500:
        y_max = float(((int(y_max) // 50) + 1) * 50)
    else:
        y_max = float(((int(y_max) // 100) + 1) * 100)

    dl_bits = [[0] * cols for _ in range(rows)]
    ul_bits = [[0] * cols for _ in range(rows)]
    guide_bits = [[0] * cols for _ in range(rows)]

    # Subtle dotted horizontal baseline only (keeps curves airy on dark bg)
    for gx in range(0, px_w, 4):
        cell_x, dx = divmod(gx, 2)
        guide_bits[rows - 1][cell_x] |= _DOT_BITS[3][dx]

    def plot_series(series: list[float], grid: list[list[int]], fill_area: bool) -> None:
        if not series:
            return
        span = px_w if len(series) >= 10 else max(2, int(px_w * (len(series) / 10.0)))
        resampled = _resample(series, min(px_w, span))
        prev_y: int | None = None
        for x, val in enumerate(resampled):
            if x >= px_w:
                break
            ratio = max(0.0, min(1.0, val / y_max))
            py = int(round((1.0 - ratio) * (px_h - 1)))
            y_start = py if prev_y is None else min(prev_y, py)
            y_end = py if prev_y is None else max(prev_y, py)
            # Connect curve + subtle vertical thickness
            for yy in range(max(0, y_start), min(px_h, y_end + 1)):
                grid[yy // 4][x // 2] |= _DOT_BITS[yy % 4][x % 2]
            if fill_area and py < px_h - 1:
                for yy in range(py + 1, px_h, 2):
                    grid[yy // 4][x // 2] |= _DOT_BITS[yy % 4][x % 2]
            prev_y = py

    plot_series(download_series, dl_bits, fill_area=False)
    plot_series(upload_series, ul_bits, fill_area=False)

    dl_color = theme.c(theme.download)
    ul_color = theme.c(theme.upload, bold=True)
    both_color = theme.c(theme.fg_hi, bold=True)
    guide_color = theme.c(theme.rule)

    lines: list[str] = []
    for r in range(rows):
        buf: list[str] = []
        active_color = ""
        for c in range(cols):
            d = dl_bits[r][c]
            u = ul_bits[r][c]
            g = guide_bits[r][c]
            mask = d | u | g
            ch = chr(0x2800 + mask) if mask else " "
            if d and u:
                col = both_color
            elif u:
                col = ul_color
            elif d:
                col = dl_color
            elif g:
                col = guide_color
            else:
                col = ""
            if col != active_color:
                if active_color:
                    buf.append(RESET)
                if col:
                    buf.append(col)
                active_color = col
            buf.append(ch)
        if active_color:
            buf.append(RESET)
        lines.append("".join(buf))
    return lines


def render_sparkline(values: list[float], max_width: int = 16) -> str:
    """Render compact 1-line Unicode block sparkline for history rows."""
    if not values:
        return ""
    pts = values[-max_width:] if len(values) > max_width else values
    hi = max(pts)
    if hi <= 0:
        return _SPARK_BLOCKS[0] * len(pts)
    out = []
    for v in pts:
        idx = min(len(_SPARK_BLOCKS) - 1, max(0, int((v / hi) * (len(_SPARK_BLOCKS) - 1))))
        out.append(_SPARK_BLOCKS[idx])
    return "".join(out)
