"""Native GTK 4 + libadwaita desktop application for TURBO (ryoku-speedtest)."""

from __future__ import annotations

import os
import threading
import time
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from ..metrics import compute_quality_badges, format_bytes, mask_ip
from ..models import MODE_ORDER, MODE_PRESETS, TestConfig, TestResult
from ..providers import CloudflareProvider, CustomHttpProvider
from ..storage import append_history, compute_deltas, export_result, load_history
from ..tui.theme import THEME_ORDER, get_theme
from .styles import build_css
from .widgets import SpeedGauge, ThroughputGraph


def _apply_css(provider: Gtk.CssProvider, css_text: str) -> None:
    if hasattr(provider, "load_from_string"):
        provider.load_from_string(css_text)
    else:
        provider.load_from_data(css_text.encode("utf-8"))


class TurboWindow(Adw.ApplicationWindow):
    """Main Ryoku-styled visual window for TURBO Speedtest."""

    def __init__(self, app: Adw.Application, config: TestConfig) -> None:
        super().__init__(application=app, title="TURBO Speedtest")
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

        self.set_default_size(920, 670)
        self.set_size_request(760, 560)
        self.add_css_class("turbo-window")

        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, self._css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
        self._reload_theme()

        self._build_ui()
        self.connect("close-request", self._on_close_request)
        GLib.idle_add(self.start_test)

    def _reload_theme(self) -> None:
        self.theme = get_theme(self.config.theme)
        _apply_css(self._css_provider, build_css(self.config.theme))

    def _build_ui(self) -> None:
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.add_css_class("turbo-header")
        header.set_show_title(False)

        # Left title brand
        left_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        dot = Gtk.Label(label="■")
        dot.add_css_class("turbo-brand-dot")
        title = Gtk.Label(label="TURBO")
        title.add_css_class("turbo-brand-title")
        sep = Gtk.Label(label="·")
        sep.add_css_class("turbo-subtitle")
        kanji = Gtk.Label(label="力")
        kanji.add_css_class("turbo-brand-kanji")
        self._meta_lbl = Gtk.Label(label=f"· {self.config.provider} · {self.config.mode}")
        self._meta_lbl.add_css_class("turbo-subtitle")

        for w in (dot, title, sep, kanji, self._meta_lbl):
            left_box.append(w)
        header.pack_start(left_box)

        # Right controls
        self._status_lbl = Gtk.Label(label="● READY")
        self._status_lbl.add_css_class("turbo-status-pill")
        header.pack_end(self._status_lbl)

        self._run_btn = Gtk.Button(label="Stop")
        self._run_btn.add_css_class("turbo-primary-btn")
        self._run_btn.connect("clicked", self._on_run_clicked)
        header.pack_end(self._run_btn)

        self._export_btn = Gtk.Button(label="Export")
        self._export_btn.add_css_class("turbo-pill-btn")
        self._export_btn.connect("clicked", self._on_export_clicked)
        header.pack_end(self._export_btn)

        self._hist_btn = Gtk.Button(label="History")
        self._hist_btn.add_css_class("turbo-pill-btn")
        self._hist_btn.connect("clicked", self._on_history_clicked)
        header.pack_end(self._hist_btn)

        self._ip_btn = Gtk.Button(label="IP: Mask" if not self.config.show_ip else "IP: Full")
        self._ip_btn.add_css_class("turbo-pill-btn")
        self._ip_btn.connect("clicked", self._on_ip_clicked)
        header.pack_end(self._ip_btn)

        self._theme_btn = Gtk.Button(label=f"Theme: {self.config.theme}")
        self._theme_btn.add_css_class("turbo-pill-btn")
        self._theme_btn.connect("clicked", self._on_theme_clicked)
        header.pack_end(self._theme_btn)

        self._mode_btn = Gtk.Button(label=f"Mode: {self.config.mode}")
        self._mode_btn.add_css_class("turbo-pill-btn")
        self._mode_btn.connect("clicked", self._on_mode_clicked)
        header.pack_end(self._mode_btn)

        toolbar.add_top_bar(header)

        # Stack for Dashboard + History
        self._toast_overlay = Adw.ToastOverlay()
        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(180)

        self._stack.add_named(self._build_dashboard_page(), "dashboard")
        self._stack.add_named(self._build_history_page(), "history")

        self._toast_overlay.set_child(self._stack)
        toolbar.set_content(self._toast_overlay)
        self.set_content(toolbar)

    def _build_dashboard_page(self) -> Gtk.Widget:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(14)
        root.set_margin_bottom(14)
        root.set_margin_start(18)
        root.set_margin_end(18)

        # 1. Dual Speed Gauge Cards
        gauges_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        gauges_row.set_homogeneous(True)

        dl_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        dl_card.add_css_class("turbo-card")
        self._dl_gauge = SpeedGauge("↓ DOWNLOAD", "download", self.theme)
        dl_card.append(self._dl_gauge)

        ul_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        ul_card.add_css_class("turbo-card")
        self._ul_gauge = SpeedGauge("↑ UPLOAD", "upload", self.theme)
        ul_card.append(self._ul_gauge)

        gauges_row.append(dl_card)
        gauges_row.append(ul_card)
        root.append(gauges_row)

        # 2. Latency Metrics + Workload Readiness Badges Card
        health_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        health_card.add_css_class("turbo-card")

        metrics_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        metrics_row.set_homogeneous(True)
        self._metric_labels: dict[str, Gtk.Label] = {}
        for key in ("PING", "JITTER", "LOSS", "BLOAT", "GRADE"):
            cell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            cell.set_halign(Gtk.Align.CENTER)
            k_lbl = Gtk.Label(label=key)
            k_lbl.add_css_class("turbo-metric-label")
            v_lbl = Gtk.Label(label="—")
            v_lbl.add_css_class("turbo-metric-value")
            cell.append(k_lbl)
            cell.append(v_lbl)
            self._metric_labels[key] = v_lbl
            metrics_row.append(cell)
        health_card.append(metrics_row)

        badges_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        badges_row.set_halign(Gtk.Align.CENTER)
        self._badge_labels: dict[str, Gtk.Label] = {}
        for lbl_name in ("4K Stream", "Live Stream", "Gaming", "Video Calls"):
            b = Gtk.Label(label=f"· {lbl_name}")
            b.add_css_class("turbo-badge-idle")
            self._badge_labels[lbl_name] = b
            badges_row.append(b)
        health_card.append(badges_row)
        root.append(health_card)

        # 3. Live Throughput Curve Card
        graph_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        graph_card.add_css_class("turbo-card")

        graph_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        g_title = Gtk.Label(label="LIVE THROUGHPUT")
        g_title.add_css_class("turbo-section-title")
        g_title.set_halign(Gtk.Align.START)
        g_title.set_hexpand(True)
        self._graph_legend = Gtk.Label(label="● Download   ● Upload")
        self._graph_legend.add_css_class("turbo-subtitle")
        graph_hdr.append(g_title)
        graph_hdr.append(self._graph_legend)
        graph_card.append(graph_hdr)

        self._graph = ThroughputGraph(self.theme)
        self._graph.set_vexpand(True)
        graph_card.append(self._graph)
        root.append(graph_card)

        # 4. Route Dossier Card
        route_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        route_card.add_css_class("turbo-card")
        grid = Gtk.Grid()
        grid.set_column_spacing(18)
        grid.set_row_spacing(4)
        grid.set_column_homogeneous(True)

        self._route_labels: dict[str, Gtk.Label] = {}
        route_items = [
            ("ISP", 0, 0),
            ("SERVER", 1, 0),
            ("IP", 0, 1),
            ("MODE", 1, 1),
        ]
        for key, col, row in route_items:
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            k_lbl = Gtk.Label(label=f"{key:<6}")
            k_lbl.add_css_class("turbo-key")
            v_lbl = Gtk.Label(label="—")
            v_lbl.add_css_class("turbo-val")
            v_lbl.set_halign(Gtk.Align.START)
            v_lbl.set_ellipsize(3)  # PANGO_ELLIPSIZE_END
            row_box.append(k_lbl)
            row_box.append(v_lbl)
            self._route_labels[key] = v_lbl
            grid.attach(row_box, col, row, 1, 1)

        route_card.append(grid)
        root.append(route_card)
        return root

    def _build_history_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(14)
        box.set_margin_bottom(14)
        box.set_margin_start(18)
        box.set_margin_end(18)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr = Gtk.Label(label="RECENT RUN HISTORY")
        hdr.add_css_class("turbo-section-title")
        hdr.set_hexpand(True)
        hdr.set_halign(Gtk.Align.START)
        back_btn = Gtk.Button(label="Back to Dashboard")
        back_btn.add_css_class("turbo-pill-btn")
        back_btn.connect("clicked", lambda _b: self._switch_page("dashboard"))
        top.append(hdr)
        top.append(back_btn)
        box.append(top)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        self._hist_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroller.set_child(self._hist_list)
        box.append(scroller)
        return box

    def _refresh_history_list(self) -> None:
        while True:
            child = self._hist_list.get_first_child()
            if child is None:
                break
            self._hist_list.remove(child)

        recent = list(reversed(self.history[-30:]))
        if not recent:
            empty = Gtk.Label(label="No saved runs yet. Complete a speedtest to record history.")
            empty.add_css_class("turbo-subtitle")
            self._hist_list.append(empty)
            return

        for run in recent:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            row.add_css_class("turbo-hist-row")
            ts = (run.timestamp or "")[:16].replace("T", " ")
            ts_lbl = Gtk.Label(label=ts)
            ts_lbl.add_css_class("turbo-subtitle")
            mode_lbl = Gtk.Label(label=f"{run.mode} ({run.streams}s)")
            mode_lbl.add_css_class("turbo-val")
            dl_lbl = Gtk.Label(label=f"↓ {run.download_mbps:.1f} Mbps")
            dl_lbl.add_css_class("turbo-metric-value")
            ul_lbl = Gtk.Label(label=f"↑ {run.upload_mbps:.1f} Mbps")
            ul_lbl.add_css_class("turbo-metric-value")
            ping_lbl = Gtk.Label(label=f"{run.idle_latency.median_ms:.1f} ms")
            ping_lbl.add_css_class("turbo-val")
            grade_lbl = Gtk.Label(label=run.grade)
            if run.grade in ("A+", "A"):
                grade_lbl.add_css_class("turbo-grade-good")
            elif run.grade in ("B", "C"):
                grade_lbl.add_css_class("turbo-grade-warn")
            else:
                grade_lbl.add_css_class("turbo-grade-bad")

            dl_lbl.set_hexpand(True)
            for w in (ts_lbl, mode_lbl, dl_lbl, ul_lbl, ping_lbl, grade_lbl):
                row.append(w)
            self._hist_list.append(row)

    def _switch_page(self, name: str) -> None:
        if name == "history":
            self._refresh_history_list()
            self._hist_btn.set_label("Dashboard")
        else:
            self._hist_btn.set_label("History")
        self._stack.set_visible_child_name(name)

    def _make_provider(self):
        if self.config.provider == "custom" or self.config.server_url or self.config.download_url or self.config.upload_url:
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
        self._run_btn.set_label("Stop")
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
        self._run_btn.set_label("Run Again")
        self._refresh_ui()
        return False

    def _on_finished(
        self, final_res: TestResult, hist: list[TestResult], deltas: tuple[float | None, float | None]
    ) -> bool:
        self.result = final_res
        self.history = hist
        self.deltas = deltas
        self.phase = "done"
        self._run_btn.set_label("Run Again")
        self._refresh_ui()
        return False

    def _on_error(self, msg: str) -> bool:
        self.phase = "error"
        self._run_btn.set_label("Retry")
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
        self._meta_lbl.set_label(f"· {r.meta.provider} · {self.config.mode} · {r.streams}s")

        dl_delta, ul_delta = self.deltas
        dl_dt = f"{'▲' if dl_delta >= 0 else '▼'} {dl_delta:+.1f}%" if (dl_delta is not None and self.phase == "done") else ""
        ul_dt = f"{'▲' if ul_delta >= 0 else '▼'} {ul_delta:+.1f}%" if (ul_delta is not None and self.phase == "done") else ""

        dl_loaded = f"{r.down_loaded_latency.median_ms:.0f} ms" if r.down_loaded_latency.samples_ms else "—"
        ul_loaded = f"{r.up_loaded_latency.median_ms:.0f} ms" if r.up_loaded_latency.samples_ms else ("skipped" if self.config.no_upload else "—")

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

        # Health metrics
        self._metric_labels["PING"].set_label(f"{r.idle_latency.median_ms:.1f} ms" if r.idle_latency.samples_ms else "—")
        self._metric_labels["JITTER"].set_label(f"{r.idle_latency.jitter_ms:.1f} ms" if r.idle_latency.samples_ms else "—")
        self._metric_labels["LOSS"].set_label(f"{r.idle_latency.loss_pct:.0f}%" if r.idle_latency.total_probes > 0 else "—")
        self._metric_labels["BLOAT"].set_label(f"+{r.bufferbloat_delta_ms:.0f} ms" if r.grade != "—" else "—")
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

        # Streaming & gaming badges
        badges = compute_quality_badges(
            r.download_mbps, r.upload_mbps, r.idle_latency.median_ms, r.idle_latency.jitter_ms
        )
        for name, ok in badges:
            b = self._badge_labels[name]
            for cls in ("turbo-badge-ok", "turbo-badge-fail", "turbo-badge-idle"):
                b.remove_css_class(cls)
            if self.phase == "done":
                b.set_label(f"{'✓' if ok else '✕'} {name}")
                b.add_css_class("turbo-badge-ok" if ok else "turbo-badge-fail")
            else:
                b.set_label(f"· {name}")
                b.add_css_class("turbo-badge-idle")

        # Graph
        peak_all = max(r.download_peak_mbps, r.upload_peak_mbps, 10.0)
        self._graph.update_series(r.download_series, r.upload_series, peak_all, theme=t)
        self._graph_legend.set_label(f"● Download   ● Upload   ·   Peak {peak_all:.1f} Mbps")

        # Route dossier
        ip_val = r.meta.ip if self.config.show_ip else mask_ip(r.meta.ip)
        colo_lbl = f"{r.meta.colo} · {r.meta.colo_city}" if r.meta.colo_city else r.meta.colo
        server_lbl = colo_lbl if r.meta.colo_city else f"{colo_lbl} · {r.meta.endpoint}"
        loc_lbl = f"{r.meta.city}, {r.meta.country}" if r.meta.country != "—" else r.meta.city

        self._route_labels["ISP"].set_label(f"{r.meta.isp} ({r.meta.asn})")
        self._route_labels["SERVER"].set_label(server_lbl)
        self._route_labels["IP"].set_label(f"{ip_val} · {loc_lbl}")
        self._route_labels["MODE"].set_label(f"{r.meta.protocol} · {r.mode} · {r.streams}s")

    def _on_run_clicked(self, _btn: Gtk.Button) -> None:
        if self._worker is not None and self._worker.is_alive():
            self._cancel_event.set()
            self._run_btn.set_label("Stopping...")
        else:
            self._switch_page("dashboard")
            self.start_test()

    def _on_mode_clicked(self, _btn: Gtk.Button) -> None:
        cur = MODE_ORDER.index(self.config.mode) if self.config.mode in MODE_ORDER else 1
        self.config.mode = MODE_ORDER[(cur + 1) % len(MODE_ORDER)]
        self._mode_btn.set_label(f"Mode: {self.config.mode}")
        self._switch_page("dashboard")
        self.start_test()

    def _on_theme_clicked(self, _btn: Gtk.Button) -> None:
        cur = THEME_ORDER.index(self.config.theme) if self.config.theme in THEME_ORDER else 0
        self.config.theme = THEME_ORDER[(cur + 1) % len(THEME_ORDER)]
        self._theme_btn.set_label(f"Theme: {self.config.theme}")
        self._reload_theme()
        self._refresh_ui()

    def _on_ip_clicked(self, _btn: Gtk.Button) -> None:
        self.config.show_ip = not self.config.show_ip
        self._ip_btn.set_label("IP: Full" if self.config.show_ip else "IP: Mask")
        self._refresh_ui()

    def _on_history_clicked(self, _btn: Gtk.Button) -> None:
        cur = self._stack.get_visible_child_name()
        self._switch_page("dashboard" if cur == "history" else "history")

    def _on_export_clicked(self, _btn: Gtk.Button) -> None:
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
