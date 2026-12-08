"""Custom Cairo drawing widgets for the frameless TURBO GTK 4 desktop UI."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from ryoku_speedtest.tui.theme import Theme, hex_to_rgb


def _rgba(hex_code: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    r, g, b = hex_to_rgb(hex_code)
    return r / 255.0, g / 255.0, b / 255.0, alpha


# Classic 7-segment display map: a=top, b=upper-right, c=lower-right,
# d=bottom, e=lower-left, f=upper-left, g=middle.
_SEGMENTS: dict[str, tuple[str, ...]] = {
    "0": ("a", "b", "c", "d", "e", "f"),
    "1": ("b", "c"),
    "2": ("a", "b", "g", "e", "d"),
    "3": ("a", "b", "g", "c", "d"),
    "4": ("f", "g", "b", "c"),
    "5": ("a", "f", "g", "c", "d"),
    "6": ("a", "f", "e", "d", "c", "g"),
    "7": ("a", "b", "c"),
    "8": ("a", "b", "c", "d", "e", "f", "g"),
    "9": ("a", "b", "c", "d", "f", "g"),
    "-": ("g",),
}


def _draw_segment_char(
    cr,
    ch: str,
    x: float,
    y: float,
    w: float,
    h: float,
    stroke: float,
    gap_adv: float = 8.0,
) -> float:
    """Draw one 7-segment digit, minus, or decimal point; return horizontal advance."""
    if ch == ".":
        r = max(1.6, stroke * 0.56)
        cx = x + r + 1.0
        cy = y + h - r
        cr.new_sub_path()
        cr.arc(cx, cy, r, 0.0, 6.283185307179586)
        cr.fill()
        return r * 2.0 + max(3.5, gap_adv * 0.85)

    segs = _SEGMENTS.get(ch, ())
    if not segs:
        return w * 0.55

    pad = stroke * 0.52
    x0 = x + pad
    x1 = x + w - pad
    y0 = y + pad
    y1 = y + h - pad
    ym = y + h * 0.5
    gap = stroke * 0.42

    cr.set_line_width(stroke)
    cr.set_line_cap(1)   # CAIRO_LINE_CAP_ROUND
    cr.set_line_join(1)  # CAIRO_LINE_JOIN_ROUND

    coords = {
        "a": (x0 + gap, y0, x1 - gap, y0),
        "b": (x1, y0 + gap, x1, ym - gap),
        "c": (x1, ym + gap, x1, y1 - gap),
        "d": (x0 + gap, y1, x1 - gap, y1),
        "e": (x0, ym + gap, x0, y1 - gap),
        "f": (x0, y0 + gap, x0, ym - gap),
        "g": (x0 + gap, ym, x1 - gap, ym),
    }
    for s in segs:
        sx0, sy0, sx1, sy1 = coords[s]
        cr.move_to(sx0, sy0)
        cr.line_to(sx1, sy1)
        cr.stroke()

    return w + gap_adv


def _draw_arrow_dir(cr, x: float, cy: float, down: bool) -> float:
    """Draw crisp vector ↓ or ↑ glyph; returns horizontal width used."""
    cr.save()
    cr.set_line_width(1.6)
    cr.set_line_cap(1)
    cr.set_line_join(1)
    top_y = cy - 4.5
    bot_y = cy + 4.5
    cx = x + 3.5
    cr.move_to(cx, top_y)
    cr.line_to(cx, bot_y)
    cr.stroke()
    if down:
        cr.move_to(cx - 3.0, bot_y - 3.0)
        cr.line_to(cx, bot_y)
        cr.line_to(cx + 3.0, bot_y - 3.0)
    else:
        cr.move_to(cx - 3.0, top_y + 3.0)
        cr.line_to(cx, top_y)
        cr.line_to(cx + 3.0, top_y + 3.0)
    cr.stroke()
    cr.restore()
    return 11.0


def _draw_delta_triangle(cr, x: float, cy: float, up: bool) -> float:
    """Draw filled ▲ or ▼ vector triangle without relying on font glyph fallback."""
    cr.save()
    if up:
        cr.move_to(x + 4.0, cy - 3.5)
        cr.line_to(x + 8.0, cy + 3.0)
        cr.line_to(x, cy + 3.0)
    else:
        cr.move_to(x, cy - 3.0)
        cr.line_to(x + 8.0, cy - 3.0)
        cr.line_to(x + 4.0, cy + 3.5)
    cr.close_path()
    cr.fill()
    cr.restore()
    return 11.0


class SpeedGauge(Gtk.DrawingArea):
    """Frameless terminal-style hero readout with medium vector 7-segment digits."""

    def __init__(self, title: str, color_attr: str, theme: Theme) -> None:
        super().__init__()
        self.title = title
        self.color_attr = color_attr
        self.theme = theme
        self.mbps: float = 0.0
        self.peak_mbps: float = 0.0
        self.subtitle: str = "peak 0.0 · 0 B · load —"
        self.delta_text: str = ""
        self.delta_positive: bool = True
        self.active: bool = False

        self.set_content_width(140)
        self.set_content_height(84)
        self.set_hexpand(True)
        self.set_draw_func(self._on_draw)

    def update_state(
        self,
        mbps: float,
        peak_mbps: float,
        subtitle: str,
        delta_text: str = "",
        delta_positive: bool = True,
        active: bool = False,
        theme: Theme | None = None,
    ) -> None:
        self.mbps = max(0.0, mbps)
        self.peak_mbps = max(0.0, peak_mbps)
        self.subtitle = subtitle
        self.delta_text = delta_text
        self.delta_positive = delta_positive
        self.active = active
        if theme is not None:
            self.theme = theme
        self.queue_draw()

    def _accent_hex(self) -> str:
        return getattr(self.theme, self.color_attr)

    def _on_draw(self, _area, cr, width: int, height: int) -> None:
        t = self.theme
        accent_hex = self._accent_hex()
        scale = min(1.0, max(0.56, width / 265.0))
        font_scale = max(0.80, scale)

        cr.save()
        cr.rectangle(0.0, 0.0, float(width), float(height))
        cr.clip()

        # 1. Header: ↓ DOWNLOAD  or  ↑ UPLOAD
        clean_title = self.title.lstrip("↓↑ ").strip() or self.title
        is_down = "DOWN" in clean_title.upper() or "↓" in self.title

        cr.set_source_rgba(*_rgba(accent_hex, 0.96))
        adv = _draw_arrow_dir(cr, 0.0, 10.5 * font_scale, down=is_down)

        cr.select_font_face("monospace", 0, 1)  # bold
        cr.set_font_size(11.5 * font_scale)
        cr.move_to(adv + 2.0, 14.5 * font_scale)
        cr.show_text(clean_title)

        # 2. Big 7-segment medium vector digits scaled proportionally to width & height
        digit_y = 24.0 * font_scale + 2.0
        max_h_by_h = max(24.0, height - digit_y - 24.0)
        max_w_by_w = max(11.0, (width - 66.0 * font_scale) / 5.4)
        digit_h = min(46.0 * scale, max_h_by_h, max_w_by_w / 0.52)
        digit_w = digit_h * 0.52
        stroke = max(2.1, 3.5 * (digit_h / 46.0))
        gap_adv = max(4.0, 8.0 * (digit_h / 46.0))

        if self.mbps > 0.0:
            val_str = f"{self.mbps:.1f}"
            cr.set_source_rgba(*_rgba(accent_hex, 1.0))
        else:
            val_str = "---.-"
            cr.set_source_rgba(*_rgba(t.muted, 0.65 if not self.active else 0.85))

        cur_x = 1.0
        for ch in val_str:
            cur_x += _draw_segment_char(cr, ch, cur_x, digit_y, digit_w, digit_h, stroke, gap_adv=gap_adv)

        # 3. Unit "Mbps" + vector triangle delta beside lower-right of digits
        unit_x = cur_x + 3.0
        cr.select_font_face("monospace", 0, 1)
        cr.set_font_size(12.5 * font_scale)
        cr.set_source_rgba(*_rgba(t.fg_hi, 0.96))
        mbps_y = digit_y + digit_h - (14.0 * font_scale if self.delta_text else 3.0)
        cr.move_to(unit_x, mbps_y)
        cr.show_text("Mbps")

        if self.delta_text:
            clean_delta = self.delta_text.lstrip("▲▼ ").strip()
            delta_up = self.delta_positive if "▼" not in self.delta_text else False
            delta_color = t.download if delta_up else t.accent
            cr.set_source_rgba(*_rgba(delta_color, 0.96))
            tri_y = digit_y + digit_h - 3.5
            tri_adv = _draw_delta_triangle(cr, unit_x, tri_y, up=delta_up)
            cr.select_font_face("monospace", 0, 0)
            cr.set_font_size(11.5 * font_scale)
            cr.move_to(unit_x + tri_adv, tri_y + 3.5)
            cr.show_text(clean_delta)

        # 4. Muted caption line directly below digits
        cr.select_font_face("monospace", 0, 0)
        cr.set_font_size(11.5 * font_scale)
        cr.set_source_rgba(*_rgba(t.muted, 0.95))
        cr.move_to(0.0, digit_y + digit_h + 18.0 * font_scale + 2.0)
        cr.show_text(self.subtitle)
        cr.restore()


def _smooth_series(vals: list[float], passes: int = 2) -> list[float]:
    """Apply endpoint-pinned 3-point weighted smoothing for fluid live curves."""
    n = len(vals)
    if n < 3:
        return list(vals)
    cur = list(vals)
    for _ in range(passes):
        nxt = [cur[0]]
        for i in range(1, n - 1):
            nxt.append(0.25 * cur[i - 1] + 0.50 * cur[i] + 0.25 * cur[i + 1])
        nxt.append(cur[-1])
        cur = nxt
    return cur


class ThroughputGraph(Gtk.DrawingArea):
    """Frameless live throughput chart using smoothed Catmull-Rom Bezier curves."""

    def __init__(self, theme: Theme) -> None:
        super().__init__()
        self.theme = theme
        self.dl_series: list[float] = []
        self.ul_series: list[float] = []
        self.peak_hint: float = 100.0

        self.set_content_width(200)
        self.set_content_height(90)
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_draw_func(self._on_draw)

    def update_series(
        self,
        dl_series: list[float],
        ul_series: list[float],
        peak_hint: float,
        theme: Theme | None = None,
    ) -> None:
        self.dl_series = list(dl_series)
        self.ul_series = list(ul_series)
        self.peak_hint = max(10.0, peak_hint)
        if theme is not None:
            self.theme = theme
        self.queue_draw()

    @staticmethod
    def _to_points(
        vals: list[float],
        left: float,
        top: float,
        plot_w: float,
        plot_h: float,
        max_val: float,
    ) -> list[tuple[float, float]]:
        smoothed = _smooth_series(vals, passes=2)
        n = len(smoothed)
        pts: list[tuple[float, float]] = []
        for idx, val in enumerate(smoothed):
            ratio_x = idx / max(1, n - 1) if n > 1 else 0.0
            ratio_y = min(1.0, max(0.0, val / max_val))
            x = left + ratio_x * plot_w
            y = top + plot_h * (1.0 - ratio_y)
            pts.append((x, y))
        return pts

    @staticmethod
    def _trace_bezier(cr, pts: list[tuple[float, float]], top: float, bottom: float) -> None:
        """Trace a smooth Catmull-Rom spline through pts using cubic Beziers."""
        n = len(pts)
        cr.move_to(pts[0][0], pts[0][1])
        if n == 2:
            cr.line_to(pts[1][0], pts[1][1])
            return

        def _clamp_y(y: float) -> float:
            return max(top, min(bottom, y))

        for i in range(n - 1):
            p_prev = pts[max(0, i - 1)]
            p0 = pts[i]
            p1 = pts[i + 1]
            p_next = pts[min(n - 1, i + 2)]

            cp1x = p0[0] + (p1[0] - p_prev[0]) / 6.0
            cp1y = _clamp_y(p0[1] + (p1[1] - p_prev[1]) / 6.0)
            cp2x = p1[0] - (p_next[0] - p0[0]) / 6.0
            cp2y = _clamp_y(p1[1] - (p_next[1] - p0[1]) / 6.0)
            cr.curve_to(cp1x, cp1y, cp2x, cp2y, p1[0], p1[1])

    def _draw_curve(
        self,
        cr,
        vals: list[float],
        hex_color: str,
        left: float,
        top: float,
        plot_w: float,
        plot_h: float,
        max_val: float,
    ) -> None:
        if not vals:
            return
        bottom = top + plot_h
        pts = self._to_points(vals, left, top, plot_w, plot_h, max_val)

        if len(pts) == 1:
            x, y = pts[0]
            cr.set_source_rgba(*_rgba(hex_color, 1.0))
            cr.arc(x, y, 3.0, 0.0, 6.283185307179586)
            cr.fill()
            return

        import cairo

        # Subtle vertical area fade under smooth curve
        grad = cairo.LinearGradient(0.0, top, 0.0, bottom)
        r, g, b, _ = _rgba(hex_color, 1.0)
        grad.add_color_stop_rgba(0.0, r, g, b, 0.11)
        grad.add_color_stop_rgba(0.75, r, g, b, 0.03)
        grad.add_color_stop_rgba(1.0, r, g, b, 0.0)

        cr.save()
        self._trace_bezier(cr, pts, top, bottom)
        cr.line_to(pts[-1][0], bottom)
        cr.line_to(pts[0][0], bottom)
        cr.close_path()
        cr.set_source(grad)
        cr.fill()
        cr.restore()

        # Crisp smooth Bezier line
        cr.save()
        cr.set_source_rgba(r, g, b, 0.96)
        cr.set_line_width(2.4)
        cr.set_line_cap(1)
        cr.set_line_join(1)
        self._trace_bezier(cr, pts, top, bottom)
        cr.stroke()

        # Soft terminal dot on latest point
        lx, ly = pts[-1]
        cr.set_source_rgba(r, g, b, 0.24)
        cr.arc(lx, ly, 5.5, 0.0, 6.283185307179586)
        cr.fill()
        cr.set_source_rgba(r, g, b, 1.0)
        cr.arc(lx, ly, 2.8, 0.0, 6.283185307179586)
        cr.fill()
        cr.restore()

    def _on_draw(self, _area, cr, width: int, height: int) -> None:
        t = self.theme
        left = 2.0
        right = max(left + 20.0, width - 2.0)
        top = 10.0
        bottom = max(top + 24.0, height - 12.0)
        plot_w = right - left
        plot_h = bottom - top

        # Minimalist terminal-style dotted bottom baseline only
        cr.save()
        cr.set_source_rgba(*_rgba(t.rule, 0.85))
        cr.set_line_width(1.0)
        cr.set_dash([1.5, 6.0])
        cr.move_to(left, bottom)
        cr.line_to(right, bottom)
        cr.stroke()
        cr.restore()

        all_vals = self.dl_series + self.ul_series
        max_val = max([self.peak_hint, *all_vals, 10.0]) * 1.08

        if not self.dl_series and not self.ul_series:
            cr.select_font_face("monospace", 0, 0)
            cr.set_font_size(11.5)
            cr.set_source_rgba(*_rgba(t.muted, 0.72))
            cr.move_to(left, top + plot_h * 0.5)
            cr.show_text("Press r or wait for live stream samples…")
            return

        self._draw_curve(cr, self.dl_series, t.download, left, top, plot_w, plot_h, max_val)
        self._draw_curve(cr, self.ul_series, t.upload, left, top, plot_w, plot_h, max_val)


class HairlineProgress(Gtk.DrawingArea):
    """Ultra-thin 1px divider that illuminates with active phase progress."""

    def __init__(self, theme: Theme) -> None:
        super().__init__()
        self.theme = theme
        self.fraction: float = 0.0
        self.color_hex: str = theme.accent
        self.active: bool = False

        self.set_content_height(3)
        self.set_hexpand(True)
        self.set_draw_func(self._on_draw)

    def update_progress(
        self,
        fraction: float,
        color_hex: str,
        active: bool = False,
        theme: Theme | None = None,
    ) -> None:
        self.fraction = max(0.0, min(1.0, fraction))
        self.color_hex = color_hex
        self.active = active
        if theme is not None:
            self.theme = theme
        self.queue_draw()

    def _on_draw(self, _area, cr, width: int, height: int) -> None:
        y = height * 0.5
        cr.set_source_rgba(*_rgba(self.theme.rule, 0.95))
        cr.set_line_width(1.0)
        cr.move_to(0.0, y)
        cr.line_to(float(width), y)
        cr.stroke()

        if self.active and self.fraction > 0.0:
            bar_w = max(8.0, float(width) * self.fraction)
            cr.set_source_rgba(*_rgba(self.color_hex, 0.98))
            cr.set_line_width(2.0)
            cr.move_to(0.0, y)
            cr.line_to(bar_w, y)
            cr.stroke()
