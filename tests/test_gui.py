"""Tests for GTK 4 + libadwaita GUI styles, widgets, desktop entry, and SVG icon."""

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from ryoku_speedtest.cli import build_parser
from ryoku_speedtest.gui.styles import build_css
from ryoku_speedtest.tui.theme import THEME_ORDER

ROOT = Path(__file__).resolve().parent.parent


class TestGUI(unittest.TestCase):
    def test_css_themes(self) -> None:
        for theme_name in THEME_ORDER:
            css = build_css(theme_name)
            self.assertIn(".turbo-window", css)
            self.assertIn(".turbo-hr", css)
            self.assertIn(".turbo-foot-btn", css)
            self.assertIn("background-color:", css)

    def test_desktop_entry_and_svg(self) -> None:
        desktop = (ROOT / "packaging" / "desktop" / "turbo.desktop").read_text(encoding="utf-8")
        self.assertIn("Name=TURBO Speedtest", desktop)
        self.assertIn("Exec=turbo-gui", desktop)
        self.assertIn("Icon=turbo", desktop)

        tree = ET.parse(ROOT / "assets" / "turbo.svg")
        root = tree.getroot()
        self.assertTrue(root.tag.endswith("svg"))

    def test_cli_gui_flag(self) -> None:
        args = build_parser().parse_args(["--gui", "--mode", "quick", "--theme", "jade"])
        self.assertTrue(args.gui)
        self.assertEqual(args.mode, "quick")
        self.assertEqual(args.theme, "jade")

    def test_gtk4_widgets_import_and_instantiate(self) -> None:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk

        if not Gtk.init_check():
            self.skipTest("No graphical display available")

        from ryoku_speedtest.gui.widgets import (
            HairlineProgress,
            SpeedGauge,
            ThroughputGraph,
            _smooth_series,
        )
        from ryoku_speedtest.tui.theme import get_theme

        self.assertEqual(_smooth_series([10.0, 100.0, 10.0], passes=1), [10.0, 55.0, 10.0])

        t = get_theme("ryoku")
        g = SpeedGauge("↓ DOWNLOAD", "download", t)
        g.update_state(320.5, 350.0, "peak 350.0", delta_text="▲ +2.0%", active=True)
        self.assertAlmostEqual(g.mbps, 320.5)

        chart = ThroughputGraph(t)
        chart.update_series([10.0, 200.0, 320.0], [5.0, 120.0, 145.0], 350.0)
        self.assertEqual(len(chart.dl_series), 3)

        bar = HairlineProgress(t)
        bar.update_progress(0.5, t.download, active=True)
        self.assertAlmostEqual(bar.fraction, 0.5)


if __name__ == "__main__":
    unittest.main()
