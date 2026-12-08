"""GTK 4 CSS stylesheets mirroring the frameless TURBO terminal themes."""

from __future__ import annotations

from ryoku_speedtest.tui.theme import get_theme


def build_css(theme_name: str = "ryoku") -> str:
    """Return minimal, frameless GTK 4 CSS for the requested theme."""
    t = get_theme(theme_name)
    return f"""
    window.turbo-window {{
        background-color: {t.bg};
        color: {t.fg};
        font-family: "SpaceMono Nerd Font", "JetBrains Mono", "Fira Code", "Adwaita Mono", monospace;
    }}

    headerbar.turbo-header {{
        background-color: {t.bg};
        background-image: none;
        border: none;
        box-shadow: none;
        min-height: 24px;
        padding: 4px 10px 0px 10px;
    }}

    headerbar.turbo-header windowcontrols button {{
        color: {t.muted};
        background: transparent;
        background-image: none;
        border: none;
        box-shadow: none;
        min-width: 24px;
        min-height: 24px;
        border-radius: 6px;
    }}

    headerbar.turbo-header windowcontrols button:hover {{
        color: {t.fg_hi};
        background-color: {t.pill_bg};
    }}

    .turbo-brand-dot {{
        color: {t.accent};
        font-size: 12px;
    }}

    .turbo-brand-title {{
        color: {t.fg_hi};
        font-weight: 700;
        font-size: 13px;
        letter-spacing: 0.4px;
    }}

    .turbo-brand-kanji {{
        color: {t.accent};
        font-weight: 700;
        font-size: 13px;
    }}

    .turbo-subtitle {{
        color: {t.muted};
        font-size: 12px;
    }}

    .turbo-status {{
        font-weight: 700;
        font-size: 12px;
        letter-spacing: 0.4px;
    }}

    .turbo-phase-idle {{ color: {t.muted}; }}
    .turbo-phase-meta {{ color: {t.muted}; }}
    .turbo-phase-ping {{ color: {t.accent}; }}
    .turbo-phase-download {{ color: {t.download}; }}
    .turbo-phase-upload {{ color: {t.upload}; }}
    .turbo-phase-done {{ color: {t.download}; }}
    .turbo-phase-error {{ color: {t.accent}; }}

    .turbo-hr {{
        background-color: {t.rule};
        min-height: 1px;
    }}

    .turbo-metric-label {{
        color: {t.muted};
        font-size: 12px;
        font-weight: 400;
    }}

    .turbo-metric-value {{
        color: {t.fg_hi};
        font-size: 12px;
        font-weight: 700;
    }}

    .turbo-grade-good {{ color: {t.download}; font-weight: 700; font-size: 12px; }}
    .turbo-grade-warn {{ color: {t.warn}; font-weight: 700; font-size: 12px; }}
    .turbo-grade-bad {{ color: {t.accent}; font-weight: 700; font-size: 12px; }}

    .turbo-ready-ok {{
        color: {t.download};
        font-size: 12px;
        font-weight: 400;
    }}

    .turbo-ready-fail {{
        color: {t.accent};
        font-size: 12px;
        font-weight: 400;
    }}

    .turbo-ready-idle {{
        color: {t.muted};
        font-size: 12px;
        font-weight: 400;
    }}

    .turbo-accent-dash {{
        color: {t.accent};
        font-weight: 700;
        font-size: 12px;
    }}

    .turbo-section-title {{
        color: {t.fg_hi};
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.6px;
    }}

    .turbo-leg-down {{
        color: {t.download};
        font-size: 12px;
    }}

    .turbo-leg-up {{
        color: {t.upload};
        font-size: 12px;
    }}

    .turbo-leg-peak {{
        color: {t.muted};
        font-size: 12px;
    }}

    .turbo-route-key {{
        color: {t.accent};
        font-size: 12px;
        font-weight: 400;
    }}

    .turbo-route-val {{
        color: {t.fg};
        font-size: 12px;
        font-weight: 400;
    }}

    button.turbo-foot-btn {{
        background: transparent;
        background-image: none;
        border: none;
        box-shadow: none;
        border-radius: 5px;
        padding: 3px 6px;
        min-height: 0;
        min-width: 0;
    }}

    button.turbo-foot-btn:hover {{
        background-color: {t.pill_bg};
    }}

    flowbox,
    flowboxchild {{
        background: transparent;
        border: none;
        outline: none;
        padding: 0;
    }}

    .turbo-foot-key {{
        color: {t.fg_hi};
        font-weight: 700;
        font-size: 12px;
    }}

    .turbo-foot-lbl {{
        color: {t.muted};
        font-weight: 400;
        font-size: 12px;
    }}

    .turbo-hist-row {{
        padding: 6px 2px;
        border-bottom: 1px solid {t.rule};
    }}

    .turbo-dl-val {{
        color: {t.download};
        font-weight: 700;
        font-size: 12px;
    }}

    .turbo-ul-val {{
        color: {t.upload};
        font-weight: 700;
        font-size: 12px;
    }}
    """
