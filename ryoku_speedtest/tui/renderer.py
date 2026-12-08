"""Frameless, minimalist, resize-responsive Ryoku TrueColor frame renderer."""

from __future__ import annotations

from ..metrics import compute_quality_badges, format_bytes, mask_ip
from ..models import MODE_PRESETS, TestConfig, TestResult
from .braille import render_braille_chart, render_sparkline
from .digits import format_speed_value, render_big_number
from .theme import RESET, Theme, display_width, get_theme, pad_visible, truncate_visible

PHASE_LABELS = {
    "idle": ("IDLE", "muted"),
    "meta": ("CONNECTING", "warn"),
    "ping": ("LATENCY", "warn"),
    "download": ("DOWNLOAD", "download"),
    "upload": ("UPLOAD", "upload"),
    "done": ("COMPLETE", "download"),
    "error": ("ERROR", "accent"),
}


def _responsive_width(cols: int, max_w: int = 116) -> int:
    if cols < 56:
        return max(24, cols - 2)
    if cols <= max_w + 4:
        return cols - 4
    return min(cols - 4, max_w)


def _grade_color(grade: str, t: Theme) -> str:
    if grade in ("A+", "A"):
        return t.download
    if grade in ("B", "C"):
        return t.warn
    if grade in ("D", "F"):
        return t.accent
    return t.muted


def _section_rule(title: str, w: int, t: Theme, suffix_ansi: str = "") -> str:
    """Render a minimal Ryoku Fastfetch-style hairline section rule."""
    prefix = f"{t.c(t.accent, bold=True)}──{RESET} {t.c(t.fg_hi, bold=True)}{title}{RESET}"
    suffix = f" {suffix_ansi}" if suffix_ansi else ""
    rule_len = max(1, w - display_width(prefix) - display_width(suffix) - 1)
    return truncate_visible(f"{prefix} {t.c(t.rule)}{'─' * rule_len}{RESET}{suffix}", w)


def _progress_rule(result: TestResult, config: TestConfig, phase: str, w: int, t: Theme) -> str:
    """Render a sleek hairline divider, or an animated progress bar while testing."""
    frac = 0.0
    col = t.rule
    if phase == "meta":
        frac = 0.08
        col = t.warn
    elif phase == "ping":
        target = max(1, config.effective_ping_count())
        frac = min(1.0, len(result.idle_latency.samples_ms) / target)
        col = t.warn
    elif phase == "download":
        target_dur = max(0.5, config.effective_duration())
        frac = min(1.0, result.download_duration_s / target_dur)
        col = t.download
    elif phase == "upload":
        target_dur = max(0.5, config.effective_duration())
        frac = min(1.0, result.upload_duration_s / target_dur)
        col = t.upload
    elif phase == "done":
        return f"{t.c(t.rule)}{'─' * w}{RESET}"

    fill = max(0, min(w, int(round(w * frac))))
    if fill == 0:
        return f"{t.c(t.rule)}{'─' * w}{RESET}"
    return f"{t.c(col)}{'━' * fill}{RESET}{t.c(t.rule)}{'─' * (w - fill)}{RESET}"


def render_dashboard(
    result: TestResult,
    config: TestConfig,
    phase: str,
    cols: int,
    rows: int,
    history: list[TestResult] | None = None,
    deltas: tuple[float | None, float | None] = (None, None),
    show_history_modal: bool = False,
    toast_msg: str = "",
    error_msg: str = "",
    clear_screen: bool = False,
) -> str:
    """Compose a frameless, centered, synchronized 24-bit ANSI frame bounded to (cols, rows)."""
    t = get_theme(config.theme)
    cols = max(30, int(cols))
    rows = max(10, int(rows))
    w = _responsive_width(cols, max_w=116)
    side_pad = " " * max(0, (cols - w) // 2)

    lines: list[str] = []

    # 1. Header bar + progress hairline
    mode_lbl = MODE_PRESETS.get(config.mode, {}).get("label", config.mode.lower())
    phase_text, phase_attr = PHASE_LABELS.get(phase, ("RUNNING", "warn"))
    phase_col = getattr(t, phase_attr, t.fg)

    left_hdr = (
        f"{t.c(t.accent, bold=True)}■{RESET} "
        f"{t.c(t.fg_hi, bold=True)}TURBO{RESET} "
        f"{t.c(t.muted)}·{RESET} "
        f"{t.c(t.accent, bold=True)}力{RESET} "
        f"{t.c(t.muted)}· {result.meta.provider.lower()} · {mode_lbl.lower()} · {result.streams}s{RESET}"
    )
    right_hdr = f"{t.c(phase_col, bold=True)}● {phase_text}{RESET}"
    left_trimmed = truncate_visible(left_hdr, max(8, w - display_width(right_hdr) - 2))
    gap_hdr = max(1, w - display_width(left_trimmed) - display_width(right_hdr))
    lines.append(pad_visible(left_trimmed + (" " * gap_hdr) + right_hdr, w))
    lines.append(_progress_rule(result, config, phase, w, t))

    if show_history_modal:
        if rows >= 26:
            lines.append("")
        hist = list(reversed(history or []))[: max(2, rows - 9)]
        lines.append(_section_rule("HISTORY", w, t, f"{t.c(t.muted)}last {len(hist)} runs{RESET}"))
        if rows >= 24:
            lines.append("")
        lines.append(
            pad_visible(
                f"{t.c(t.muted)}{'TIME':<16}  {'MODE':<8}  {'DOWN':>9}  {'UP':>9}  {'PING':>7}  {'GRADE':<5}  {'WAVE'}{RESET}",
                w,
            )
        )
        if not hist:
            lines.append(pad_visible(f"{t.c(t.muted)}No saved runs yet. Complete a test to record history.{RESET}", w))
        else:
            dl_vals = [r.download_mbps for r in reversed(hist)]
            spark_full = render_sparkline(dl_vals, max_width=len(hist))
            for idx, r in enumerate(hist):
                ts = (r.timestamp or "")[:16].replace("T", " ")
                gc = _grade_color(r.grade, t)
                sp = spark_full[len(hist) - 1 - idx] if idx < len(spark_full) else " "
                lines.append(
                    pad_visible(
                        f"{t.c(t.fg)}{ts:<16}{RESET}  "
                        f"{t.c(t.muted)}{r.mode:<8}{RESET}  "
                        f"{t.c(t.download)}{r.download_mbps:>6.1f} Mb{RESET}  "
                        f"{t.c(t.upload)}{r.upload_mbps:>6.1f} Mb{RESET}  "
                        f"{t.c(t.warn)}{r.idle_latency.median_ms:>4.1f} ms{RESET}  "
                        f"{t.c(gc, bold=True)}{r.grade:<5}{RESET}  "
                        f"{t.c(t.download)}{sp}{RESET}",
                        w,
                    )
                )
        lines.append(f"{t.c(t.rule)}{'─' * w}{RESET}")
        lines.append(
            truncate_visible(
                f"{t.c(t.fg_hi)}h{RESET} {t.c(t.muted)}close{RESET}   {t.c(t.fg_hi)}r{RESET} {t.c(t.muted)}run{RESET}   {t.c(t.fg_hi)}q{RESET} {t.c(t.muted)}quit{RESET}",
                w,
            )
        )
    else:
        dl_active = result.download_mbps > 0 or phase in ("download", "upload", "done")
        ul_active = result.upload_mbps > 0 or phase in ("upload", "done")
        dl_lbl_col = t.download if dl_active else t.muted
        ul_lbl_col = t.upload if (ul_active and not config.no_upload) else t.muted
        dl_delta, ul_delta = deltas

        dl_delta_txt = ""
        if dl_delta is not None and phase == "done":
            arrow = "▲" if dl_delta >= 0 else "▼"
            dcol = t.download if dl_delta >= 0 else t.accent
            dl_delta_txt = f"  {t.c(dcol)}{arrow} {dl_delta:+.1f}%{RESET}"

        ul_delta_txt = ""
        if ul_delta is not None and phase == "done":
            arrow = "▲" if ul_delta >= 0 else "▼"
            ucol = t.upload if ul_delta >= 0 else t.accent
            ul_delta_txt = f"  {t.c(ucol)}{arrow} {ul_delta:+.1f}%{RESET}"

        dl_loaded = f"{result.down_loaded_latency.median_ms:.0f} ms" if result.down_loaded_latency.samples_ms else "—"
        ul_loaded = (
            f"{result.up_loaded_latency.median_ms:.0f} ms"
            if result.up_loaded_latency.samples_ms
            else ("skipped" if config.no_upload else "—")
        )

        # 2. Hero: compact inline for small/narrow panes (w < 68 or rows < 20), 3-row digits otherwise
        if w < 68 or rows < 20:
            dl_v = f"{result.download_mbps:.1f}" if dl_active else "--.-"
            ul_v = f"{result.upload_mbps:.1f}" if ul_active else "--.-"
            lines.append(
                pad_visible(
                    f"{t.c(dl_lbl_col, bold=True)}↓ DOWNLOAD {dl_v} Mbps{RESET}  "
                    f"{t.c(t.fg_hi, bold=True)}peak {result.download_peak_mbps:.1f}{RESET}  "
                    f"{t.c(t.muted)}{format_bytes(result.download_bytes)} · load {dl_loaded}{RESET}{dl_delta_txt}",
                    w,
                )
            )
            lines.append(
                pad_visible(
                    f"{t.c(ul_lbl_col, bold=True)}↑ UPLOAD   {ul_v} Mbps{RESET}  "
                    f"{t.c(t.fg_hi, bold=True)}peak {result.upload_peak_mbps:.1f}{RESET}  "
                    f"{t.c(t.muted)}{format_bytes(result.upload_bytes)} · load {ul_loaded}{RESET}{ul_delta_txt}",
                    w,
                )
            )
        else:
            lines.append("")
            col_gap = 4
            col_w = (w - col_gap) // 2
            right_col_w = w - col_w - col_gap
            dl_val_str = format_speed_value(result.download_mbps) if dl_active else "--.-"
            ul_val_str = format_speed_value(result.upload_mbps) if ul_active else "--.-"
            d0, d1, d2 = render_big_number(dl_val_str)
            u0, u1, u2 = render_big_number(ul_val_str)
            gap_sp = " " * col_gap

            lines.append(
                pad_visible(f"{t.c(dl_lbl_col, bold=True)}↓ DOWNLOAD{RESET}", col_w)
                + gap_sp
                + pad_visible(f"{t.c(ul_lbl_col, bold=True)}↑ UPLOAD{RESET}", right_col_w)
            )
            lines.append(
                pad_visible(f"{t.c(dl_lbl_col, bold=True)}{d0}{RESET}", col_w)
                + gap_sp
                + pad_visible(f"{t.c(ul_lbl_col, bold=True)}{u0}{RESET}", right_col_w)
            )
            lines.append(
                pad_visible(f"{t.c(dl_lbl_col, bold=True)}{d1}{RESET}  {t.c(t.fg_hi, bold=True)}Mbps{RESET}", col_w)
                + gap_sp
                + pad_visible(f"{t.c(ul_lbl_col, bold=True)}{u1}{RESET}  {t.c(t.fg_hi, bold=True)}Mbps{RESET}", right_col_w)
            )
            lines.append(
                pad_visible(f"{t.c(dl_lbl_col, bold=True)}{d2}{RESET}{dl_delta_txt}", col_w)
                + gap_sp
                + pad_visible(f"{t.c(ul_lbl_col, bold=True)}{u2}{RESET}{ul_delta_txt}", right_col_w)
            )
            lines.append(
                pad_visible(f"{t.c(t.muted)}peak {result.download_peak_mbps:.1f} · {format_bytes(result.download_bytes)} · load {dl_loaded}{RESET}", col_w)
                + gap_sp
                + pad_visible(f"{t.c(t.muted)}peak {result.upload_peak_mbps:.1f} · {format_bytes(result.upload_bytes)} · load {ul_loaded}{RESET}", right_col_w)
            )

        # 3. Latency & readiness strip
        if rows >= 24:
            lines.append("")
        idle_med = f"{result.idle_latency.median_ms:.1f} ms" if result.idle_latency.samples_ms else "—"
        jitter_s = f"{result.idle_latency.jitter_ms:.1f} ms" if result.idle_latency.samples_ms else "—"
        loss_s = f"{result.idle_latency.loss_pct:.0f}%" if result.idle_latency.total_probes > 0 else "—"
        bloat_s = f"+{result.bufferbloat_delta_ms:.0f} ms" if result.grade != "—" else "—"
        gcol = _grade_color(result.grade, t)

        lines.append(f"{t.c(t.rule)}{'─' * w}{RESET}")
        metric_strip = (
            f"{t.c(t.muted)}PING{RESET} {t.c(t.fg_hi, bold=True)}{idle_med}{RESET}   "
            f"{t.c(t.muted)}JITTER{RESET} {t.c(t.fg)}{jitter_s}{RESET}   "
            f"{t.c(t.muted)}LOSS{RESET} {t.c(t.fg)}{loss_s}{RESET}   "
            f"{t.c(t.muted)}BLOAT{RESET} {t.c(t.fg)}{bloat_s}{RESET}   "
            f"{t.c(t.muted)}GRADE{RESET} {t.c(gcol, bold=True)}{result.grade}{RESET}"
        )
        lines.append(pad_visible(metric_strip, w))

        if rows >= 14:
            badges = compute_quality_badges(
                result.download_mbps,
                result.upload_mbps,
                result.idle_latency.median_ms,
                result.idle_latency.jitter_ms,
            )
            if phase == "done":
                ready_items = [
                    f"{t.c(t.download if ok else t.accent, bold=True)}{'✓' if ok else '✕'}{RESET} {t.c(t.fg if ok else t.muted)}{lbl}{RESET}"
                    for lbl, ok in badges
                ]
            else:
                ready_items = [f"{t.c(t.muted)}· {lbl}{RESET}" for lbl, _ in badges]
            lines.append(pad_visible("   ".join(ready_items), w))
        lines.append(f"{t.c(t.rule)}{'─' * w}{RESET}")

        # 4. Adaptive Live Braille Wave
        show_route = rows >= 17
        route_rows = (4 if rows >= 28 else 3) if show_route else 0
        avail_chart = rows - len(lines) - route_rows - 2 - (1 if rows >= 26 else 0)
        if avail_chart >= 3:
            if rows >= 26:
                lines.append("")
            peak_all = max(result.download_peak_mbps, result.upload_peak_mbps, 10.0)
            wave_legend = (
                f"{t.c(t.download)}● down{RESET}  "
                f"{t.c(t.upload)}● up{RESET}  "
                f"{t.c(t.muted)}{peak_all:.0f}M{RESET}"
            )
            lines.append(_section_rule("LIVE", w, t, wave_legend))
            chart_h = max(3, min(12, avail_chart - 1))
            lines.extend(
                render_braille_chart(
                    result.download_series,
                    result.upload_series,
                    width_cols=w,
                    height_rows=chart_h,
                    theme=t,
                    peak_hint=peak_all,
                )
            )

        # 5. Minimal Route Dossier
        if show_route and rows - len(lines) >= 4:
            if rows >= 28:
                lines.append("")
            lines.append(_section_rule("ROUTE", w, t))
            ip_val = result.meta.ip if config.show_ip else mask_ip(result.meta.ip)
            colo_lbl = f"{result.meta.colo} · {result.meta.colo_city}" if result.meta.colo_city else result.meta.colo
            loc_lbl = f"{result.meta.city}, {result.meta.country}" if result.meta.country != "—" else result.meta.city
            server_lbl = colo_lbl if result.meta.colo_city else f"{colo_lbl} · {result.meta.endpoint}"

            if w < 64:
                lines.append(pad_visible(f"{t.c(t.accent)}ISP{RESET} {result.meta.isp} · {server_lbl}", w))
                lines.append(pad_visible(f"{t.c(t.accent)}IP {RESET} {ip_val} · {result.mode} · {result.streams}s", w))
            else:
                half_w = (w - 3) // 2

                def kv(k: str, v: str, width_lim: int) -> str:
                    raw = f"{t.c(t.accent)}{k:<7}{RESET} {t.c(t.fg)}{v}{RESET}"
                    return pad_visible(raw, width_lim)

                lines.append(
                    kv("ISP", f"{result.meta.isp} ({result.meta.asn})", half_w)
                    + "   "
                    + kv("SERVER", server_lbl, w - half_w - 3)
                )
                lines.append(
                    kv("IP", f"{ip_val} {t.c(t.muted)}· {loc_lbl}{RESET}", half_w)
                    + "   "
                    + kv("MODE", f"{result.meta.protocol} · {result.mode} · {result.streams}s", w - half_w - 3)
                )

        # 6. Whisper-quiet Footer
        if rows >= 28 and len(lines) + 2 <= rows:
            lines.append("")
        if error_msg:
            lines.append(truncate_visible(f"{t.c(t.accent, bold=True)}error{RESET} {t.c(t.fg)}{error_msg}{RESET}", w))
        elif toast_msg:
            lines.append(truncate_visible(f"{t.c(t.download, bold=True)}✓{RESET} {t.c(t.fg)}{toast_msg}{RESET}", w))
        else:
            footer = (
                f"{t.c(t.fg_hi)}r{RESET} {t.c(t.muted)}run{RESET}   "
                f"{t.c(t.fg_hi)}m{RESET} {t.c(t.muted)}mode({config.mode}){RESET}   "
                f"{t.c(t.fg_hi)}h{RESET} {t.c(t.muted)}history{RESET}   "
                f"{t.c(t.fg_hi)}i{RESET} {t.c(t.muted)}ip({'full' if config.show_ip else 'mask'}){RESET}   "
                f"{t.c(t.fg_hi)}t{RESET} {t.c(t.muted)}{config.theme}{RESET}   "
                f"{t.c(t.fg_hi)}e{RESET} {t.c(t.muted)}export{RESET}   "
                f"{t.c(t.fg_hi)}q{RESET} {t.c(t.muted)}quit{RESET}"
            )
            lines.append(truncate_visible(footer, w))

    # Strict bounding guarantees: never exceed rows or cols on any terminal size
    if len(lines) > rows:
        lines = lines[: max(1, rows - 1)] + [lines[-1]]
    bounded = [truncate_visible(ln, w) for ln in lines[:rows]]

    top_pad_n = max(0, min(2, (rows - len(bounded)) // 2))
    top_pad = "\n" * top_pad_n
    padded_frame = "\n".join(side_pad + ln + "\x1b[K" for ln in bounded)
    prefix = "\x1b[?2026h\x1b[2J\x1b[H" if clear_screen else "\x1b[?2026h\x1b[H"
    return prefix + top_pad + padded_frame + "\x1b[J\x1b[?2026l"


def render_simple(result: TestResult, config: TestConfig, deltas: tuple[float | None, float | None] = (None, None)) -> str:
    """Render a minimal Ryoku dossier printout for `--simple`."""
    t = get_theme(config.theme)
    w = 68
    ip_val = result.meta.ip if config.show_ip else mask_ip(result.meta.ip)
    dl_delta, ul_delta = deltas
    dl_dt = f" {dl_delta:+.1f}%" if dl_delta is not None else ""
    ul_dt = f" {ul_delta:+.1f}%" if ul_delta is not None else ""
    gcol = _grade_color(result.grade, t)
    colo_lbl = f"{result.meta.colo} · {result.meta.colo_city}" if result.meta.colo_city else result.meta.colo

    dl_spark = render_sparkline(result.download_series, max_width=16)
    ul_spark = render_sparkline(result.upload_series, max_width=16)
    badges = compute_quality_badges(
        result.download_mbps,
        result.upload_mbps,
        result.idle_latency.median_ms,
        result.idle_latency.jitter_ms,
    )
    ready_str = "   ".join(
        f"{t.c(t.download if ok else t.accent, bold=True)}{'✓' if ok else '✕'}{RESET} {t.c(t.fg if ok else t.muted)}{lbl}{RESET}"
        for lbl, ok in badges
    )

    out = [
        "",
        f"  {t.c(t.accent, bold=True)}■{RESET} {t.c(t.fg_hi, bold=True)}TURBO{RESET} {t.c(t.muted)}·{RESET} {t.c(t.accent, bold=True)}力{RESET} {t.c(t.muted)}· {result.meta.provider} · {result.mode} · {result.streams}s{RESET}",
        f"  {t.c(t.rule)}{'─' * w}{RESET}",
        f"  {t.c(t.accent)}↓ DOWN{RESET}    {t.c(t.download, bold=True)}{result.download_mbps:>7.2f} Mbps{RESET}{t.c(t.muted)}{dl_dt:<9}{RESET} {t.c(t.download)}{dl_spark}{RESET}",
        f"  {t.c(t.accent)}↑ UP{RESET}      {t.c(t.upload, bold=True)}{result.upload_mbps:>7.2f} Mbps{RESET}{t.c(t.muted)}{ul_dt:<9}{RESET} {t.c(t.upload)}{ul_spark}{RESET}",
        f"  {t.c(t.accent)}PING{RESET}      {t.c(t.warn, bold=True)}{result.idle_latency.median_ms:>7.1f} ms{RESET}   {t.c(t.muted)}jitter {result.idle_latency.jitter_ms:.1f} ms · bloat +{result.bufferbloat_delta_ms:.0f} ms · {RESET}{t.c(gcol, bold=True)}{result.grade}{RESET}",
        f"  {t.c(t.accent)}READY{RESET}     {ready_str}",
        f"  {t.c(t.rule)}{'─' * w}{RESET}",
        f"  {t.c(t.accent)}ISP{RESET}       {t.c(t.fg)}{result.meta.isp} ({result.meta.asn}){RESET}",
        f"  {t.c(t.accent)}ROUTE{RESET}     {t.c(t.fg)}{ip_val} · {result.meta.city}, {result.meta.country} → {colo_lbl}{RESET}",
        "",
    ]
    return "\n".join(out)


def render_history_cli(history: list[TestResult], theme_name: str = "ryoku") -> str:
    """Render saved run history table for `--history`."""
    t = get_theme(theme_name)
    if not history:
        return f"\n  {t.c(t.muted)}No saved speedtest history yet. Run `ryoku-speedtest` first.{RESET}\n"

    recent = list(reversed(history[-15:]))
    dl_vals = [r.download_mbps for r in reversed(recent)]
    spark = render_sparkline(dl_vals, max_width=len(recent))

    lines = [
        "",
        f"  {t.c(t.accent, bold=True)}■{RESET} {t.c(t.fg_hi, bold=True)}TURBO HISTORY{RESET} {t.c(t.muted)}({len(history)} runs){RESET}",
        f"  {t.c(t.rule)}{'─' * 72}{RESET}",
        f"  {t.c(t.muted)}{'TIME':<16}  {'MODE':<8}  {'DOWN':>9}  {'UP':>9}  {'PING':>7}  {'GRADE':<5}  {'WAVE'}{RESET}",
    ]
    for idx, r in enumerate(recent):
        ts = (r.timestamp or "")[:16].replace("T", " ")
        gc = _grade_color(r.grade, t)
        sp = spark[len(recent) - 1 - idx] if idx < len(spark) else " "
        lines.append(
            f"  {t.c(t.fg)}{ts:<16}{RESET}  "
            f"{t.c(t.muted)}{r.mode:<8}{RESET}  "
            f"{t.c(t.download)}{r.download_mbps:>6.1f} Mb{RESET}  "
            f"{t.c(t.upload)}{r.upload_mbps:>6.1f} Mb{RESET}  "
            f"{t.c(t.warn)}{r.idle_latency.median_ms:>4.1f} ms{RESET}  "
            f"{t.c(gc, bold=True)}{r.grade:<5}{RESET}  "
            f"{t.c(t.download)}{sp}{RESET}"
        )
    lines.append("")
    return "\n".join(lines)
