"""Native GTK 4 + libadwaita desktop application for TURBO (ryoku-speedtest)."""

from __future__ import annotations

import os
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from ..metrics import compute_quality_badges, format_bytes, mask_ip
from ..models import MODE_ORDER, TestConfig, TestResult
from ..providers import CloudflareProvider, CustomHttpProvider
from ..storage import append_history, compute_deltas, export_result, load_history
from ..tui.theme import THEME_ORDER, get_theme
from .styles import build_css
from .widgets import HairlineProgress, SpeedGauge, ThroughputGraph


def _apply_css(provider: Gtk.CssProvider, css_text: str) -> None:
    if hasattr(provider, "load_from_string"):
        provider.load_from_string(css_text)
    else:
        provider.load_from_data(css_text.encode("utf-8"))


def _make_hairline() -> Gtk.Box:
    line = Gtk.Box()
    line.add_css_class("turbo-hr")
    line.set_hexpand(True)
    line.set_valign(Gtk.Align.CENTER)
    return line


def _make_section_header(title: str, trailing: Gtk.Widget | None = None) -> Gtk.Box:
    """Create a terminal-style `── TITLE ────────────` hairline section row."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

    dash = Gtk.Label(label="──")
    dash.add_css_class("turbo-accent-dash")
    lbl = Gtk.Label(label=title)
    lbl.add_css_class("turbo-section-title")
    rule = _make_hairline()

    row.append(dash)
    row.append(lbl)
    row.append(rule)
    if trailing is not None:
        row.append(trailing)
    return row


class TurboWindow(Adw.ApplicationWindow):
    """Main frameless Ryoku-styled desktop window mirroring the terminal TUI."""

    def __init__(self, app: Adw.Application, config: TestConfig) -> None:
        super().__init__(application=app, title="TURBO")
        self.config = config
        self.theme = get_theme(config.theme)
        self.history: list[TestResult] = load_history()
        self.deltas: tuple[float | None, float | None] = (None, None)
        self.phase = "idle"
        self.result = TestResult(
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
            mode=config.mode,
            streams=config.effective_streams(),
        )
        self._cancel_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._css_provider = Gtk.CssProvider()

        self.set_default_size(900, 620)
        self.set_size_request(460, 380)
        self.add_css_class("turbo-window")

        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, self._css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
        self._reload_theme()

        self._build_ui()
        self._install_shortcuts()
        self.connect("close-request", self._on_close_request)
        GLib.idle_add(self.start_test)

    def _reload_theme(self) -> None:
        self.theme = get_theme(self.config.theme)
        _apply_css(self._css_provider, build_css(self.config.theme))

    def _make_footer_item(
        self, key_char: str, label_text: str, handler
    ) -> tuple[Gtk.Button, Gtk.Label]:
        btn = Gtk.Button()
        btn.add_css_class("turbo-foot-btn")
        btn.set_focus_on_click(False)
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        k_lbl = Gtk.Label(label=key_char)
        k_lbl.add_css_class("turbo-foot-key")
        t_lbl = Gtk.Label(label=label_text)
        t_lbl.add_css_class("turbo-foot-lbl")
        box.append(k_lbl)
        box.append(t_lbl)
        btn.set_child(box)
        btn.connect("clicked", handler)
        return btn, t_lbl

    def _make_wrap_box(self, col_spacing: int, row_spacing: int = 4) -> Gtk.FlowBox:
        fb = Gtk.FlowBox()
        fb.set_selection_mode(Gtk.SelectionMode.NONE)
        fb.set_homogeneous(False)
        fb.set_min_children_per_line(1)
        fb.set_max_children_per_line(8)
        fb.set_column_spacing(col_spacing)
        fb.set_row_spacing(row_spacing)
        fb.set_can_focus(False)
        return fb

    def _build_ui(self) -> None:
        toolbar = Adw.ToolbarView()

        # Seamless minimal window header (close button only, matches canvas color)
        header = Adw.HeaderBar()
        header.add_css_class("turbo-header")
        header.set_show_title(False)
        toolbar.add_top_bar(header)

        self._toast_overlay = Adw.ToastOverlay()
        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(150)

        self._stack.add_named(self._build_dashboard_page(), "dashboard")
        self._stack.add_named(self._build_history_page(), "history")

        self._toast_overlay.set_child(self._stack)
        toolbar.set_content(self._toast_overlay)
        self.set_content(toolbar)

    def _build_dashboard_page(self) -> Gtk.Widget:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_margin_top(2)
        root.set_margin_bottom(16)
        root.set_margin_start(24)
        root.set_margin_end(24)

        # 1. Terminal-identical top title line
        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        dot = Gtk.Label(label="■")
        dot.add_css_class("turbo-brand-dot")
        title = Gtk.Label(label="TURBO")
        title.add_css_class("turbo-brand-title")
        sep = Gtk.Label(label="·")
        sep.add_css_class("turbo-subtitle")
        kanji = Gtk.Label(label="力")
        kanji.add_css_class("turbo-brand-kanji")
        self._meta_lbl = Gtk.Label(
            label=f"· {self.config.provider} · {self.config.mode} · {self.config.effective_streams()}s"
        )
        self._meta_lbl.add_css_class("turbo-subtitle")
        self._meta_lbl.set_hexpand(True)
        self._meta_lbl.set_halign(Gtk.Align.START)
        self._meta_lbl.set_ellipsize(3)  # PANGO_ELLIPSIZE_END

        self._status_lbl = Gtk.Label(label="● READY")
        self._status_lbl.add_css_class("turbo-status")
        self._status_lbl.add_css_class("turbo-phase-idle")

        for w in (dot, title, sep, kanji, self._meta_lbl, self._status_lbl):
            hdr_row.append(w)
        root.append(hdr_row)

        # 2. Hairline divider + subtle active phase progress
        self._progress_bar = HairlineProgress(self.theme)
        root.append(self._progress_bar)

        # 3. Frameless 2-column Hero Readout
        hero_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        hero_row.set_homogeneous(True)
        hero_row.set_margin_top(4)
        hero_row.set_margin_bottom(2)

        self._dl_gauge = SpeedGauge("↓ DOWNLOAD", "download", self.theme)
        self._ul_gauge = SpeedGauge("↑ UPLOAD", "upload", self.theme)
        hero_row.append(self._dl_gauge)
        hero_row.append(self._ul_gauge)
        root.append(hero_row)

        # 4. Hairline + Latency Row + Bare Readiness Row + Hairline (wrappable on narrow windows)
        root.append(_make_hairline())

        metrics_row = self._make_wrap_box(col_spacing=18, row_spacing=4)
        self._metric_labels: dict[str, Gtk.Label] = {}
        for key in ("PING", "JITTER", "LOSS", "BLOAT", "GRADE"):
            cell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            k_lbl = Gtk.Label(label=key)
            k_lbl.add_css_class("turbo-metric-label")
            v_lbl = Gtk.Label(label="—")
            v_lbl.add_css_class("turbo-metric-value")
            cell.append(k_lbl)
            cell.append(v_lbl)
            self._metric_labels[key] = v_lbl
            metrics_row.append(cell)
        root.append(metrics_row)

        ready_row = self._make_wrap_box(col_spacing=16, row_spacing=4)
        self._badge_labels: dict[str, Gtk.Label] = {}
        for lbl_name in ("4K Stream", "Live Stream", "Gaming", "Video Calls"):
            b = Gtk.Label(label=f"· {lbl_name}")
            b.add_css_class("turbo-ready-idle")
            self._badge_labels[lbl_name] = b
            ready_row.append(b)
        root.append(ready_row)

        root.append(_make_hairline())

        # 5. Live Bezier Throughput Section
        legend_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        leg_down = Gtk.Label(label="● down")
        leg_down.add_css_class("turbo-leg-down")
        leg_up = Gtk.Label(label="● up")
        leg_up.add_css_class("turbo-leg-up")
        self._graph_peak_lbl = Gtk.Label(label="0M")
        self._graph_peak_lbl.add_css_class("turbo-leg-peak")
        legend_box.append(leg_down)
        legend_box.append(leg_up)
        legend_box.append(self._graph_peak_lbl)

        root.append(_make_section_header("LIVE", trailing=legend_box))

        self._graph = ThroughputGraph(self.theme)
        self._graph.set_vexpand(True)
        root.append(self._graph)

        # 6. Route Dossier Section (frameless 2x2 grid)
        root.append(_make_section_header("ROUTE"))

        grid = Gtk.Grid()
        grid.set_column_spacing(32)
        grid.set_row_spacing(4)
        grid.set_column_homogeneous(True)

        self._route_labels: dict[str, Gtk.Label] = {}
        for key, col, row in (("ISP", 0, 0), ("SERVER", 1, 0), ("IP", 0, 1), ("MODE", 1, 1)):
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            k_lbl = Gtk.Label(label=f"{key:<6}")
            k_lbl.add_css_class("turbo-route-key")
            v_lbl = Gtk.Label(label="—")
            v_lbl.add_css_class("turbo-route-val")
            v_lbl.set_halign(Gtk.Align.START)
            v_lbl.set_ellipsize(3)  # PANGO_ELLIPSIZE_END
            row_box.append(k_lbl)
            row_box.append(v_lbl)
            self._route_labels[key] = v_lbl
            grid.attach(row_box, col, row, 1, 1)
        root.append(grid)

        # 7. Quiet Clickable Terminal-Style Footer (wraps smoothly on narrow windows)
        footer = self._make_wrap_box(col_spacing=10, row_spacing=2)
        footer.set_margin_top(4)

        run_btn, self._run_foot_lbl = self._make_footer_item("r", "stop", self._on_run_clicked)
        mode_btn, self._mode_foot_lbl = self._make_footer_item(
            "m", f"mode({self.config.mode})", self._on_mode_clicked
        )
        hist_btn, _ = self._make_footer_item("h", "history", self._on_history_clicked)
        ip_btn, self._ip_foot_lbl = self._make_footer_item(
            "i", "ip(full)" if self.config.show_ip else "ip(mask)", self._on_ip_clicked
        )
        theme_btn, self._theme_foot_lbl = self._make_footer_item(
            "t", self.config.theme, self._on_theme_clicked
        )
        exp_btn, _ = self._make_footer_item("e", "export", self._on_export_clicked)
        quit_btn, _ = self._make_footer_item("q", "quit", lambda _b: self.close())

        for w in (run_btn, mode_btn, hist_btn, ip_btn, theme_btn, exp_btn, quit_btn):
            footer.append(w)
        root.append(footer)
        return root

    def _build_history_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(2)
        box.set_margin_bottom(16)
        box.set_margin_start(24)
        box.set_margin_end(24)

        box.append(_make_section_header("HISTORY"))

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        self._hist_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroller.set_child(self._hist_list)
        box.append(scroller)

        footer = self._make_wrap_box(col_spacing=12, row_spacing=2)
        close_btn, _ = self._make_footer_item("h", "close", lambda _b: self._switch_page("dashboard"))
        run_btn, _ = self._make_footer_item("r", "run", self._on_run_clicked)
        quit_btn, _ = self._make_footer_item("q", "quit", lambda _b: self.close())
        for w in (close_btn, run_btn, quit_btn):
            footer.append(w)
        box.append(footer)
        return box

    def _install_shortcuts(self) -> None:
        ctrl = Gtk.EventControllerKey()
        ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(ctrl)

    def _on_key_pressed(self, _ctrl, keyval: int, _keycode: int, _state: Gdk.ModifierType) -> bool:
        on_history = self._stack.get_visible_child_name() == "history"
        if keyval == Gdk.KEY_Escape:
            if on_history:
                self._switch_page("dashboard")
                return True
            self.close()
            return True

        ch = chr(Gdk.keyval_to_unicode(keyval)).lower() if Gdk.keyval_to_unicode(keyval) else ""
        if ch == "q":
            self.close()
            return True
        if ch == "h":
            self._switch_page("dashboard" if on_history else "history")
            return True
        if ch == "r":
            self._on_run_clicked(None)
            return True
        if on_history:
            return False
        if ch == "m":
            self._on_mode_clicked(None)
            return True
        if ch == "i":
            self._on_ip_clicked(None)
            return True
        if ch == "t":
            self._on_theme_clicked(None)
            return True
        if ch == "e":
            self._on_export_clicked(None)
            return True
        return False

    def _refresh_history_list(self) -> None:
        while True:
            child = self._hist_list.get_first_child()
            if child is None:
                break
            self._hist_list.remove(child)

        recent = list(reversed(self.history[-30:]))
        if not recent:
            empty = Gtk.Label(label="No saved runs yet. Press r to run a test.")
            empty.add_css_class("turbo-subtitle")
            empty.set_halign(Gtk.Align.START)
            self._hist_list.append(empty)
            return

        for run in recent:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
            row.add_css_class("turbo-hist-row")
            ts = (run.timestamp or "")[:16].replace("T", " ")
            ts_lbl = Gtk.Label(label=ts)
            ts_lbl.add_css_class("turbo-subtitle")
            mode_lbl = Gtk.Label(label=f"{run.mode} ({run.streams}s)")
            mode_lbl.add_css_class("turbo-route-val")
            dl_lbl = Gtk.Label(label=f"↓ {run.download_mbps:.1f} Mbps")
            dl_lbl.add_css_class("turbo-dl-val")
            ul_lbl = Gtk.Label(label=f"↑ {run.upload_mbps:.1f} Mbps")
            ul_lbl.add_css_class("turbo-ul-val")
            ping_lbl = Gtk.Label(label=f"{run.idle_latency.median_ms:.1f} ms")
            ping_lbl.add_css_class("turbo-route-val")
            grade_lbl = Gtk.Label(label=run.grade)
            if run.grade in ("A+", "A"):
                grade_lbl.add_css_class("turbo-grade-good")
            elif run.grade in ("B", "C"):
                grade_lbl.add_css_class("turbo-grade-warn")
            else:
                grade_lbl.add_css_class("turbo-grade-bad")

            dl_lbl.set_hexpand(True)
            dl_lbl.set_halign(Gtk.Align.END)
            ul_lbl.set_halign(Gtk.Align.END)
            for w in (ts_lbl, mode_lbl, dl_lbl, ul_lbl, ping_lbl, grade_lbl):
                row.append(w)
            self._hist_list.append(row)

    def _switch_page(self, name: str) -> None:
        if name == "history":
            self._refresh_history_list()
        self._stack.set_visible_child_name(name)

    def _make_provider(self):
        if (
            self.config.provider == "custom"
            or self.config.server_url
            or self.config.download_url
            or self.config.upload_url
        ):
            return CustomHttpProvider(
                server_url=self.config.server_url,
                download_url=self.config.download_url,
                upload_url=self.config.upload_url,
                ping_url=self.config.ping_url,
            )
        return CloudflareProvider()

    def start_test(self) -> bool:
        if self._worker is not None and self._worker.is_alive():
            self._cancel_event.set()
            self._worker.join(timeout=1.0)
        self._cancel_event.clear()

        self.phase = "meta"
        self.deltas = (None, None)
        self.result = TestResult(
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
            mode=self.config.mode,
            streams=self.config.effective_streams(),
        )
        self._run_foot_lbl.set_label("stop")
        self._refresh_ui()

        def worker() -> None:
            try:
                provider = self._make_provider()

                def on_stage(stage: str, snapshot: TestResult) -> None:
                    GLib.idle_add(self._on_progress, stage, snapshot)

                final_res = provider.run_full_test(
                    self.config, cancel_event=self._cancel_event, on_stage=on_stage
                )
                if self._cancel_event.is_set():
                    GLib.idle_add(self._on_stopped)
                    return

                deltas = compute_deltas(final_res, self.history)
                hist = self.history
                if self.config.save_history:
                    hist = append_history(final_res, show_ip=self.config.show_ip)
                GLib.idle_add(self._on_finished, final_res, hist, deltas)
            except Exception as exc:
                GLib.idle_add(self._on_error, str(exc))

        self._worker = threading.Thread(target=worker, daemon=True)
        self._worker.start()
        return False

    def _on_progress(self, stage: str, snapshot: TestResult) -> bool:
        self.phase = stage
        self.result = snapshot
        self._refresh_ui()
        return False

    def _on_stopped(self) -> bool:
        self.phase = "idle"
        self._run_foot_lbl.set_label("run")
        self._refresh_ui()
        return False

    def _on_finished(
        self,
        final_res: TestResult,
        hist: list[TestResult],
        deltas: tuple[float | None, float | None],
    ) -> bool:
        self.result = final_res
        self.history = hist
        self.deltas = deltas
        self.phase = "done"
        self._run_foot_lbl.set_label("run")
        self._refresh_ui()
        return False

    def _on_error(self, msg: str) -> bool:
        self.phase = "error"
        self._run_foot_lbl.set_label("retry")
        self._refresh_ui()
        self._toast_overlay.add_toast(Adw.Toast.new(f"Error: {msg}"))
        return False

    def _refresh_ui(self) -> None:
        r = self.result
        t = self.theme

        phase_text = {
            "idle": "● READY",
            "meta": "● CONNECTING",
            "ping": "● LATENCY",
            "download": "● DOWNLOAD",
            "upload": "● UPLOAD",
            "done": "● COMPLETE",
            "error": "● ERROR",
        }.get(self.phase, "● RUNNING")
        self._status_lbl.set_label(phase_text)
        for cls in (
            "turbo-phase-idle",
            "turbo-phase-meta",
            "turbo-phase-ping",
            "turbo-phase-download",
            "turbo-phase-upload",
            "turbo-phase-done",
            "turbo-phase-error",
        ):
            self._status_lbl.remove_css_class(cls)
        self._status_lbl.add_css_class(f"turbo-phase-{self.phase}" if self.phase in {
            "idle", "meta", "ping", "download", "upload", "done", "error"
        } else "turbo-phase-idle")

        self._meta_lbl.set_label(f"· {r.meta.provider} · {self.config.mode} · {r.streams}s")

        # Subtle hairline progress bar
        if self.phase == "meta":
            self._progress_bar.update_progress(0.10, t.muted, active=True, theme=t)
        elif self.phase == "ping":
            self._progress_bar.update_progress(0.22, t.accent, active=True, theme=t)
        elif self.phase == "download":
            frac = 0.25 + 0.45 * min(1.0, max(0.08, len(r.download_series) / 36.0))
            self._progress_bar.update_progress(frac, t.download, active=True, theme=t)
        elif self.phase == "upload":
            frac = 0.70 + 0.30 * min(1.0, max(0.08, len(r.upload_series) / 36.0))
            self._progress_bar.update_progress(frac, t.upload, active=True, theme=t)
        else:
            self._progress_bar.update_progress(0.0, t.rule, active=False, theme=t)

        dl_delta, ul_delta = self.deltas
        dl_dt = (
            f"{'▲' if dl_delta >= 0 else '▼'} {dl_delta:+.1f}%"
            if (dl_delta is not None and self.phase == "done")
            else ""
        )
        ul_dt = (
            f"{'▲' if ul_delta >= 0 else '▼'} {ul_delta:+.1f}%"
            if (ul_delta is not None and self.phase == "done")
            else ""
        )

        dl_loaded = f"{r.down_loaded_latency.median_ms:.0f} ms" if r.down_loaded_latency.samples_ms else "—"
        ul_loaded = (
            f"{r.up_loaded_latency.median_ms:.0f} ms"
            if r.up_loaded_latency.samples_ms
            else ("skipped" if self.config.no_upload else "—")
        )

        self._dl_gauge.update_state(
            mbps=r.download_mbps,
            peak_mbps=r.download_peak_mbps,
            subtitle=f"peak {r.download_peak_mbps:.1f} · {format_bytes(r.download_bytes)} · load {dl_loaded}",
            delta_text=dl_dt,
            delta_positive=(dl_delta is None or dl_delta >= 0),
            active=(self.phase == "download"),
            theme=t,
        )
        self._ul_gauge.update_state(
            mbps=r.upload_mbps,
            peak_mbps=r.upload_peak_mbps,
            subtitle=f"peak {r.upload_peak_mbps:.1f} · {format_bytes(r.upload_bytes)} · load {ul_loaded}",
            delta_text=ul_dt,
            delta_positive=(ul_delta is None or ul_delta >= 0),
            active=(self.phase == "upload"),
            theme=t,
        )

        # Health metrics row
        self._metric_labels["PING"].set_label(
            f"{r.idle_latency.median_ms:.1f} ms" if r.idle_latency.samples_ms else "—"
        )
        self._metric_labels["JITTER"].set_label(
            f"{r.idle_latency.jitter_ms:.1f} ms" if r.idle_latency.samples_ms else "—"
        )
        self._metric_labels["LOSS"].set_label(
            f"{r.idle_latency.loss_pct:.0f}%" if r.idle_latency.total_probes > 0 else "—"
        )
        self._metric_labels["BLOAT"].set_label(
            f"+{r.bufferbloat_delta_ms:.0f} ms" if r.grade != "—" else "—"
        )
        g_lbl = self._metric_labels["GRADE"]
        g_lbl.set_label(r.grade)
        for cls in ("turbo-grade-good", "turbo-grade-warn", "turbo-grade-bad", "turbo-metric-value"):
            g_lbl.remove_css_class(cls)
        if r.grade in ("A+", "A"):
            g_lbl.add_css_class("turbo-grade-good")
        elif r.grade in ("B", "C"):
            g_lbl.add_css_class("turbo-grade-warn")
        elif r.grade in ("D", "F"):
            g_lbl.add_css_class("turbo-grade-bad")
        else:
            g_lbl.add_css_class("turbo-metric-value")

        # Bare terminal-style readiness indicators
        badges = compute_quality_badges(
            r.download_mbps, r.upload_mbps, r.idle_latency.median_ms, r.idle_latency.jitter_ms
        )
        for name, ok in badges:
            b = self._badge_labels[name]
            for cls in ("turbo-ready-ok", "turbo-ready-fail", "turbo-ready-idle"):
                b.remove_css_class(cls)
            if self.phase == "done":
                b.set_label(f"{'✓' if ok else '✕'} {name}")
                b.add_css_class("turbo-ready-ok" if ok else "turbo-ready-fail")
            else:
                b.set_label(f"· {name}")
                b.add_css_class("turbo-ready-idle")

        # Live throughput chart
        peak_all = max(r.download_peak_mbps, r.upload_peak_mbps, 10.0)
        self._graph.update_series(r.download_series, r.upload_series, peak_all, theme=t)
        self._graph_peak_lbl.set_label(f"{peak_all:.0f}M")

        # Route dossier
        ip_val = r.meta.ip if self.config.show_ip else mask_ip(r.meta.ip)
        colo_lbl = f"{r.meta.colo} · {r.meta.colo_city}" if r.meta.colo_city else r.meta.colo
        server_lbl = colo_lbl if r.meta.colo_city else f"{colo_lbl} · {r.meta.endpoint}"
        loc_lbl = f"{r.meta.city}, {r.meta.country}" if r.meta.country != "—" else r.meta.city

        self._route_labels["ISP"].set_label(f"{r.meta.isp} ({r.meta.asn})")
        self._route_labels["SERVER"].set_label(server_lbl)
        self._route_labels["IP"].set_label(f"{ip_val} · {loc_lbl}")
        self._route_labels["MODE"].set_label(f"{r.meta.protocol} · {r.mode} · {r.streams}s")

    def _on_run_clicked(self, _btn: Gtk.Button | None) -> None:
        if self._worker is not None and self._worker.is_alive():
            self._cancel_event.set()
            self._run_foot_lbl.set_label("stopping")
        else:
            self._switch_page("dashboard")
            self.start_test()

    def _on_mode_clicked(self, _btn: Gtk.Button | None) -> None:
        cur = MODE_ORDER.index(self.config.mode) if self.config.mode in MODE_ORDER else 1
        self.config.mode = MODE_ORDER[(cur + 1) % len(MODE_ORDER)]
        self._mode_foot_lbl.set_label(f"mode({self.config.mode})")
        self._switch_page("dashboard")
        self.start_test()

    def _on_theme_clicked(self, _btn: Gtk.Button | None) -> None:
        cur = THEME_ORDER.index(self.config.theme) if self.config.theme in THEME_ORDER else 0
        self.config.theme = THEME_ORDER[(cur + 1) % len(THEME_ORDER)]
        self._theme_foot_lbl.set_label(self.config.theme)
        self._reload_theme()
        self._refresh_ui()

    def _on_ip_clicked(self, _btn: Gtk.Button | None) -> None:
        self.config.show_ip = not self.config.show_ip
        self._ip_foot_lbl.set_label("ip(full)" if self.config.show_ip else "ip(mask)")
        self._refresh_ui()

    def _on_history_clicked(self, _btn: Gtk.Button | None) -> None:
        cur = self._stack.get_visible_child_name()
        self._switch_page("dashboard" if cur == "history" else "history")

    def _on_export_clicked(self, _btn: Gtk.Button | None) -> None:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        out = export_result(
            self.result,
            os.path.join(os.path.expanduser("~"), f"turbo-speedtest-{stamp}.md"),
            show_ip=self.config.show_ip,
        )
        self._toast_overlay.add_toast(Adw.Toast.new(f"Saved report to {out}"))

    def _on_close_request(self, _win: Adw.ApplicationWindow) -> bool:
        self._cancel_event.set()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=0.5)
        return False


class TurboApplication(Adw.Application):
    """Adw.Application wrapper managing desktop lifecycle."""

    def __init__(self, config: TestConfig) -> None:
        super().__init__(application_id="io.github.aliheidari3650.turbo")
        self.config = config
        self._window: TurboWindow | None = None

    def do_activate(self) -> None:
        style_mgr = Adw.StyleManager.get_default()
        style_mgr.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        if self._window is None:
            self._window = TurboWindow(self, self.config)
        self._window.present()


def launch_gui(config: TestConfig | None = None) -> int:
    """Run the native GTK 4 + libadwaita desktop app."""
    cfg = config or TestConfig()
    app = TurboApplication(cfg)
    return int(app.run([]))
