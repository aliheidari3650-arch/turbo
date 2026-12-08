"""Tests for Braille charting, CJK/ANSI width calculations, and TUI rendering."""

import unittest

from ryoku_speedtest.metrics import compute_latency_stats
from ryoku_speedtest.models import ServerMeta, TestConfig, TestResult
from ryoku_speedtest.tui.braille import render_braille_chart, render_sparkline
from ryoku_speedtest.tui.digits import format_speed_value, render_big_number
from ryoku_speedtest.tui.renderer import render_dashboard, render_simple
from ryoku_speedtest.tui.theme import display_width, get_theme, pad_visible, strip_ansi


class TestBrailleAndTUI(unittest.TestCase):
    def test_display_width_ansi_and_cjk(self) -> None:
        text = "\x1b[38;2;226;52;42m■ RYOKU · 力\x1b[0m"
        # '■ RYOKU · ' = 10 cols, '力' = 2 cols => 12 cols
        self.assertEqual(display_width(text), 12)
        padded = pad_visible(text, 20)
        self.assertEqual(display_width(padded), 20)

    def test_braille_chart_dimensions(self) -> None:
        t = get_theme("ryoku")
        lines = render_braille_chart([10, 50, 120, 140], [5, 25, 40], width_cols=30, height_rows=5, theme=t)
        self.assertEqual(len(lines), 5)
        for line in lines:
            self.assertEqual(display_width(line), 30)

        empty = render_braille_chart([], [], width_cols=20, height_rows=4, theme=t)
        self.assertEqual(len(empty), 4)
        for line in empty:
            self.assertEqual(display_width(line), 20)

    def test_sparkline_and_big_digits(self) -> None:
        sp = render_sparkline([10.0, 50.0, 100.0])
        self.assertEqual(len(sp), 3)
        self.assertEqual(format_speed_value(482.64), "482.6")
        self.assertEqual(format_speed_value(1240.3), "1240")
        r0, r1, r2 = render_big_number("482.6")
        self.assertEqual(display_width(r0), display_width(r1))
        self.assertEqual(display_width(r1), display_width(r2))

    def test_dashboard_and_simple_render(self) -> None:
        res = TestResult(
            timestamp="2026-12-08T15:00:00",
            mode="standard",
            streams=6,
            meta=ServerMeta(provider="Cloudflare", isp="DemoFiber", asn="AS64512", ip="203.0.113.99", city="Frankfurt", country="DE", colo="FRA", colo_city="Frankfurt"),
            idle_latency=compute_latency_stats([14.2, 15.0, 16.1]),
            down_loaded_latency=compute_latency_stats([20.1, 21.0]),
            up_loaded_latency=compute_latency_stats([24.0, 26.2]),
            download_mbps=482.6,
            download_peak_mbps=512.0,
            download_bytes=250_000_000,
            upload_mbps=94.2,
            upload_peak_mbps=105.0,
            upload_bytes=60_000_000,
            grade="A",
            bufferbloat_delta_ms=9.0,
            download_series=[120, 280, 440, 482, 512, 490],
            upload_series=[45, 82, 95, 94],
        )
        cfg = TestConfig(mode="standard", theme="ryoku", show_ip=False)

        frame = render_dashboard(res, cfg, phase="done", cols=100, rows=34, show_history_modal=False)
        clean = strip_ansi(frame)
        self.assertIn("TURBO", clean)
        self.assertIn("4K Stream", clean)
        self.assertIn("Live Stream", clean)
        self.assertIn("Gaming", clean)
        self.assertIn("Video Calls", clean)
        self.assertIn("203.0.113.•••", clean)
        self.assertIn("DemoFiber", clean)

        simple = strip_ansi(render_simple(res, cfg))
        self.assertIn("TURBO", simple)
        self.assertIn("482.60 Mbps", simple)
        self.assertIn("94.20 Mbps", simple)
        self.assertIn("Live Stream", simple)
        self.assertIn("203.0.113.•••", simple)

    def test_dashboard_responsive_resize_bounds(self) -> None:
        res = TestResult(
            timestamp="2026-12-08T15:00:00",
            mode="standard",
            streams=6,
            meta=ServerMeta(provider="Cloudflare", isp="DemoFiber", asn="AS64512", ip="203.0.113.99", city="Frankfurt", country="DE", colo="FRA", colo_city="Frankfurt"),
            idle_latency=compute_latency_stats([14.2, 15.0, 16.1]),
            download_mbps=482.6,
            download_peak_mbps=512.0,
            upload_mbps=94.2,
            upload_peak_mbps=105.0,
            grade="A",
            download_series=[120, 280, 440, 482, 512, 490],
            upload_series=[45, 82, 95, 94],
        )
        cfg = TestConfig(mode="standard", theme="ryoku", show_ip=False)
        for cols, rows in ((44, 14), (60, 20), (80, 24), (120, 38), (160, 48)):
            frame = render_dashboard(res, cfg, phase="done", cols=cols, rows=rows, clear_screen=True)
            self.assertIn("\x1b[2J", frame)
            clean = frame.replace("\x1b[?2026h", "").replace("\x1b[?2026l", "").replace("\x1b[2J", "").replace("\x1b[H", "").replace("\x1b[J", "").replace("\x1b[K", "")
            vlines = clean.split("\n")
            self.assertLessEqual(len(vlines), rows, f"overflowed rows={rows}")
            for ln in vlines:
                self.assertLessEqual(display_width(ln), cols, f"overflowed cols={cols}")


if __name__ == "__main__":
    unittest.main()
