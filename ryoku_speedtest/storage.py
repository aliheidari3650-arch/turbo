"""Local JSON history persistence, delta comparison, and Markdown/JSON export."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .metrics import format_bytes, mask_ip
from .models import TestResult

MAX_HISTORY_ENTRIES = 200


def history_file_path() -> Path:
    """Return the XDG-compliant history file path."""
    data_home = os.environ.get("XDG_DATA_HOME") or os.path.join(Path.home(), ".local", "share")
    return Path(data_home) / "ryoku-speedtest" / "history.json"


def load_history(limit: int | None = None) -> list[TestResult]:
    """Load saved runs ordered from oldest to newest."""
    path = history_file_path()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        items = [TestResult.from_dict(item) for item in raw if isinstance(item, dict)]
        if limit is not None and limit > 0:
            return items[-limit:]
        return items
    except Exception:
        return []


def append_history(result: TestResult, show_ip: bool = False) -> list[TestResult]:
    """Append a completed run to history (capped at MAX_HISTORY_ENTRIES)."""
    path = history_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: list[dict[str, Any]] = []
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing = [x for x in loaded if isinstance(x, dict)]
        except Exception:
            existing = []

    ip_fn = None if show_ip else mask_ip
    existing.append(result.to_dict(mask_ip_fn=ip_fn))
    if len(existing) > MAX_HISTORY_ENTRIES:
        existing = existing[-MAX_HISTORY_ENTRIES:]

    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)
    return [TestResult.from_dict(x) for x in existing]


def compute_deltas(current: TestResult, history: list[TestResult]) -> tuple[float | None, float | None]:
    """Return percentage delta vs. recent average for download and upload."""
    # Exclude exact matching timestamp if already saved
    prior = [r for r in history if r.timestamp != current.timestamp and r.download_mbps > 0]
    if not prior:
        return None, None
    recent = prior[-5:]
    avg_dl = sum(r.download_mbps for r in recent) / len(recent)
    dl_delta = ((current.download_mbps - avg_dl) / avg_dl) * 100.0 if avg_dl > 0 else None

    ul_prior = [r.upload_mbps for r in recent if r.upload_mbps > 0]
    if ul_prior and current.upload_mbps > 0:
        avg_ul = sum(ul_prior) / len(ul_prior)
        ul_delta = ((current.upload_mbps - avg_ul) / avg_ul) * 100.0 if avg_ul > 0 else None
    else:
        ul_delta = None
    return dl_delta, ul_delta


def export_result(result: TestResult, out_path: str | Path, show_ip: bool = False) -> Path:
    """Export a TestResult as JSON or Markdown depending on file extension."""
    target = Path(out_path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    ip_fn = None if show_ip else mask_ip

    if target.suffix.lower() in {".md", ".markdown"}:
        ip_display = result.meta.ip if show_ip else mask_ip(result.meta.ip)
        lines = [
            "# TURBO Speedtest Report",
            "",
            f"- **Timestamp:** `{result.timestamp}`",
            f"- **Provider:** `{result.meta.provider}` (`{result.meta.endpoint}`)",
            f"- **Mode:** `{result.mode}` ({result.streams} streams)",
            f"- **Grade / Bufferbloat:** **`{result.grade}`** (`+{result.bufferbloat_delta_ms:.1f} ms`)",
            "",
            "## Throughput & Latency",
            "",
            "| Metric | Value | Details |",
            "| --- | --- | --- |",
            f"| Download | **{result.download_mbps:.2f} Mbps** | Peak {result.download_peak_mbps:.2f} Mbps · {format_bytes(result.download_bytes)} · Loaded {result.down_loaded_latency.median_ms:.1f} ms |",
            f"| Upload | **{result.upload_mbps:.2f} Mbps** | Peak {result.upload_peak_mbps:.2f} Mbps · {format_bytes(result.upload_bytes)} · Loaded {result.up_loaded_latency.median_ms:.1f} ms |",
            f"| Idle Latency | **{result.idle_latency.median_ms:.1f} ms** | Min {result.idle_latency.min_ms:.1f} ms · p95 {result.idle_latency.p95_ms:.1f} ms · Jitter {result.idle_latency.jitter_ms:.1f} ms · Loss {result.idle_latency.loss_pct:.1f}% |",
            "",
            "## Connection Dossier",
            "",
            f"- **ISP:** {result.meta.isp} ({result.meta.asn})",
            f"- **IP:** `{ip_display}`",
            f"- **Location:** {result.meta.city}, {result.meta.country}",
            f"- **Server / Colo:** {result.meta.colo}" + (f" ({result.meta.colo_city})" if result.meta.colo_city else ""),
            f"- **Protocol:** {result.meta.protocol}",
            "",
        ]
        target.write_text("\n".join(lines), encoding="utf-8")
    else:
        payload = result.to_dict(mask_ip_fn=ip_fn)
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return target
