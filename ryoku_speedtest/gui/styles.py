"""GTK 4 CSS stylesheets matching Ryoku Dark and switchable TURBO themes."""

from __future__ import annotations

from ..tui.theme import get_theme


def build_css(theme_name: str = "ryoku") -> str:
    """Generate clean GTK 4 CSS for the given theme name."""
    t = get_theme(theme_name)
    return f"""
window, .turbo-window {{
  background-color: {t.bg};
  color: {t.fg};
  font-family: "SpaceMono Nerd Font", "Noto Sans Mono", monospace;
}}

headerbar, .turbo-header {{
  background-color: {t.bg};
  color: {t.fg_hi};
  border-bottom: 1px solid {t.rule};
  box-shadow: none;
  padding: 6px 10px;
}}

.turbo-brand-dot {{
  color: {t.accent};
  font-size: 16px;
  font-weight: 700;
}}

.turbo-brand-title {{
  color: {t.fg_hi};
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 1px;
}}

.turbo-brand-kanji {{
  color: {t.accent};
  font-size: 15px;
  font-weight: 700;
}}

.turbo-subtitle {{
  color: {t.muted};
  font-size: 12px;
}}

.turbo-card {{
  background-color: {t.card_bg};
  border: 1px solid {t.rule};
  border-radius: 14px;
  padding: 14px 18px;
}}

.turbo-section-title {{
  color: {t.fg_hi};
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 1px;
}}

.turbo-metric-label {{
  color: {t.muted};
  font-size: 11px;
  font-weight: 700;
}}

.turbo-metric-value {{
  color: {t.fg_hi};
  font-size: 14px;
  font-weight: 700;
}}

.turbo-grade-good {{
  color: {t.download};
  font-size: 15px;
  font-weight: 700;
}}

.turbo-grade-warn {{
  color: {t.warn};
  font-size: 15px;
  font-weight: 700;
}}

.turbo-grade-bad {{
  color: {t.accent};
  font-size: 15px;
  font-weight: 700;
}}

.turbo-badge-ok {{
  background-color: alpha({t.download}, 0.14);
  color: {t.download};
  border: 1px solid alpha({t.download}, 0.35);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11px;
  font-weight: 700;
}}

.turbo-badge-fail {{
  background-color: alpha({t.accent}, 0.12);
  color: {t.accent};
  border: 1px solid alpha({t.accent}, 0.30);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11px;
}}

.turbo-badge-idle {{
  background-color: alpha({t.muted}, 0.10);
  color: {t.muted};
  border: 1px solid alpha({t.rule}, 0.8);
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11px;
}}

.turbo-key {{
  color: {t.accent};
  font-size: 12px;
  font-weight: 700;
}}

.turbo-val {{
  color: {t.fg};
  font-size: 12px;
}}

.turbo-pill-btn {{
  background-color: {t.card_bg};
  color: {t.fg};
  border: 1px solid {t.rule};
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
}}

.turbo-pill-btn:hover {{
  border-color: {t.muted};
  color: {t.fg_hi};
}}

.turbo-primary-btn {{
  background-color: {t.accent};
  color: #ffffff;
  border: none;
  border-radius: 999px;
  padding: 6px 16px;
  font-size: 12px;
  font-weight: 700;
}}

.turbo-primary-btn:hover {{
  background-color: shade({t.accent}, 1.12);
}}

.turbo-status-pill {{
  background-color: {t.pill_bg};
  color: {t.fg_hi};
  border: 1px solid {t.rule};
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 11px;
  font-weight: 700;
}}

.turbo-hist-row {{
  background-color: {t.card_bg};
  border: 1px solid {t.rule};
  border-radius: 10px;
  padding: 10px 14px;
}}
"""
