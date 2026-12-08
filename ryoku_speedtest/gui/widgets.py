"""Custom Cairo-drawn speedometer arc gauges and live throughput waveform widget."""

from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from ..tui.theme import Theme, hex_to_rgb


def _rgb_f(hex_color: str) -> tuple[float, float, float]:
    r, g, b = hex_to_rgb(hex_color)
    return r / 255.0, g / 255.0, b / 255.0


class SpeedGauge(Gtk.DrawingArea):
    """Minimalist 220-degree Cairo arc gauge for Download or Upload throughput."""

    def __init__(self, title: str, color_attr: str, theme: Theme) -> None:
        super().__init__()
        self.title = title
        self.color_attr = color_attr
        self.theme = theme
        self.mbps = 0.0
        self.peak_mbps = 0.0
        self.subtitle = "peak — · — · load —"
        self.delta_text = ""
        self.delta_positive = True
        self.active = False

        self.set_content_width(280)
        self.set_content_height(185)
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

    def _on_draw(self, _area: Gtk.DrawingArea, cr: cairo.Context, width: int, height: int) -> None:
        t = self.theme
        accent_hex = getattr(t, self.color_attr, t.download)
        ar, ag, ab = _rgb_f(accent_hex)
        mr, mg, mb = _rgb_f(t.muted)
        rr, rg, rb = _rgb_f(t.rule)
        fr, fg, fb = _rgb_f(t.fg_hi)

        cx = width / 2.0
        radius = max(48.0, min(width * 0.34, height * 0.45))
        cy = height * 0.52

        # 220-degree sweep from 160 deg to 380 deg
        start_ang = math.radians(160)
        sweep_ang = math.radians(220)
        end_ang = start_ang + sweep_ang

        # Background track
        cr.set_line_width(9.0)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(rr, rg, rb, 0.9)
        cr.arc(cx, cy, radius, start_ang, end_ang)
        cr.stroke()

        # Adaptive scale ceiling (smooth feel from 1 Mbps up to multi-Gbps)
        scale_max = max(50.0, self.peak_mbps * 1.15, self.mbps * 1.15)
        for cap in (50.0, 100.0, 250.0, 500.0, 1000.0, 2500.0, 5000.0):
            if scale_max <= cap:
                scale_max = cap
                break
        ratio = min(1.0, max(0.0, self.mbps / scale_max))

        # Active arc
        if ratio > 0.005:
            cur_end = start_ang + sweep_ang * ratio
            # Soft glow
            cr.set_line_width(15.0)
            cr.set_source_rgba(ar, ag, ab, 0.16 if self.active else 0.10)
            cr.arc(cx, cy, radius, start_ang, cur_end)
            cr.stroke()

            cr.set_line_width(9.0)
            cr.set_source_rgba(ar, ag, ab, 1.0)
            cr.arc(cx, cy, radius, start_ang, cur_end)
            cr.stroke()

        # Title at top of gauge
        cr.select_font_face("SpaceMono Nerd Font", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12.0)
        cr.set_source_rgba(ar, ag, ab, 1.0 if (self.active or self.mbps > 0) else 0.7)
        ext = cr.text_extents(self.title)
        cr.move_to(cx - ext.width / 2.0, max(16.0, cy - radius - 14.0))
        cr.show_text(self.title)

        # Big center Mbps readout
        val_txt = f"{self.mbps:.1f}" if self.mbps > 0 else "0.0"
        cr.set_font_size(34.0)
        cr.set_source_rgba(fr, fg, fb, 1.0 if self.mbps > 0 else 0.45)
        ext = cr.text_extents(val_txt)
        cr.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + 6.0)
        cr.show_text(val_txt)

        # Unit + Delta
        cr.select_font_face("SpaceMono Nerd Font", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(12.0)
        unit_txt = f"Mbps  {self.delta_text}".strip() if self.delta_text else "Mbps"
        u_ext = cr.text_extents(unit_txt)
        cr.set_source_rgba(mr, mg, mb, 0.95)
        if self.delta_text and not self.delta_positive:
            err_r, err_g, err_b = _rgb_f(t.accent)
            cr.set_source_rgba(err_r, err_g, err_b, 0.95)
        elif self.delta_text and self.delta_positive:
            cr.set_source_rgba(ar, ag, ab, 0.95)
        cr.move_to(cx - u_ext.width / 2.0 - u_ext.x_bearing, cy + 28.0)
        cr.show_text(unit_txt)

        # Subtitle footer inside card
        cr.set_font_size(11.0)
        cr.set_source_rgba(mr, mg, mb, 0.9)
        s_ext = cr.text_extents(self.subtitle)
        cr.move_to(cx - s_ext.width / 2.0 - s_ext.x_bearing, min(height - 6.0, cy + radius * 0.72 + 22.0))
        cr.show_text(self.subtitle)


class ThroughputGraph(Gtk.DrawingArea):
    """Anti-aliased live Cairo dual-series throughput curve."""

    def __init__(self, theme: Theme) -> None:
        super().__init__()
        self.theme = theme
        self.dl_series: list[float] = []
        self.ul_series: list[float] = []
        self.peak_hint: float = 10.0

        self.set_content_height(150)
        self.set_hexpand(True)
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

    def _on_draw(self, _area: Gtk.DrawingArea, cr: cairo.Context, width: int, height: int) -> None:
        t = self.theme
        rr, rg, rb = _rgb_f(t.rule)
        mr, mg, mb = _rgb_f(t.muted)
        dr, dg, db = _rgb_f(t.download)
        ur, ug, ub = _rgb_f(t.upload)

        pad_l, pad_r, pad_t, pad_b = 10.0, 10.0, 12.0, 14.0
        plot_w = max(40.0, width - pad_l - pad_r)
        plot_h = max(30.0, height - pad_t - pad_b)

        all_vals = [v for v in (self.dl_series + self.ul_series) if v > 0]
        y_max = max(all_vals + [self.peak_hint, 10.0])
        if y_max <= 50:
            y_max = float(((int(y_max) // 10) + 1) * 10)
        elif y_max <= 500:
            y_max = float(((int(y_max) // 50) + 1) * 50)
        else:
            y_max = float(((int(y_max) // 100) + 1) * 100)

        # Subtle horizontal gridlines (baseline + mid + top)
        cr.set_line_width(1.0)
        cr.set_dash([3.0, 4.0])
        cr.set_source_rgba(rr, rg, rb, 0.85)
        for frac in (0.0, 0.5, 1.0):
            gy = pad_t + plot_h * (1.0 - frac)
            cr.move_to(pad_l, gy)
            cr.line_to(pad_l + plot_w, gy)
            cr.stroke()
        cr.set_dash([])

        def draw_curve(series: list[float], rgb: tuple[float, float, float]) -> None:
            if len(series) < 2:
                return
            r, g, b = rgb
            n = len(series)
            span_w = plot_w if n >= 12 else plot_w * (n / 12.0)
            pts: list[tuple[float, float]] = []
            for idx, val in enumerate(series):
                px = pad_l + (idx / max(1, n - 1)) * span_w
                py = pad_t + plot_h * (1.0 - min(1.0, max(0.0, val / y_max)))
                pts.append((px, py))

            # Soft gradient area fill
            pat = cairo.LinearGradient(0, pad_t, 0, pad_t + plot_h)
            pat.add_color_stop_rgba(0.0, r, g, b, 0.24)
            pat.add_color_stop_rgba(1.0, r, g, b, 0.01)
            cr.move_to(pts[0][0], pad_t + plot_h)
            for px, py in pts:
                cr.line_to(px, py)
            cr.line_to(pts[-1][0], pad_t + plot_h)
            cr.close_path()
            cr.set_source(pat)
            cr.fill()

            # Smooth stroke line
            cr.set_line_width(2.4)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_source_rgba(r, g, b, 0.96)
            cr.move_to(pts[0][0], pts[0][1])
            for px, py in pts[1:]:
                cr.line_to(px, py)
            cr.stroke()

        draw_curve(self.dl_series, (dr, dg, db))
        draw_curve(self.ul_series, (ur, ug, ub))

        # Top-left scale hint
        cr.select_font_face("SpaceMono Nerd Font", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.5)
        cr.set_source_rgba(mr, mg, mb, 0.85)
        cr.move_to(pad_l + 2.0, pad_t - 2.0)
        cr.show_text(f"{y_max:.0f} Mbps")
