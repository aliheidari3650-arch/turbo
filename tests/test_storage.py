"""Tests for XDG history persistence, capping, deltas, and export."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from ryoku_speedtest.models import ServerMeta, TestResult
from ryoku_speedtest.storage import (
    MAX_HISTORY_ENTRIES,
    append_history,
    compute_deltas,
    export_result,
    load_history,
)


class TestStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._old_xdg = os.environ.get("XDG_DATA_HOME")
        os.environ["XDG_DATA_HOME"] = self._tmpdir.name

    def tearDown(self) -> None:
        if self._old_xdg is None:
            os.environ.pop("XDG_DATA_HOME", None)
        else:
            os.environ["XDG_DATA_HOME"] = self._old_xdg
        self._tmpdir.cleanup()

    def _sample_result(self, ts: str, dl: float, ul: float) -> TestResult:
        return TestResult(
            timestamp=ts,
            mode="quick",
            streams=4,
            meta=ServerMeta(ip="203.0.113.55"),
            download_mbps=dl,
            upload_mbps=ul,
            grade="A+",
        )

    def test_append_load_and_deltas(self) -> None:
        append_history(self._sample_result("2026-12-08T10:00:00", 100.0, 50.0))
        append_history(self._sample_result("2026-12-08T11:00:00", 100.0, 50.0))
        hist = load_history()
        self.assertEqual(len(hist), 2)
        # IP should be masked in storage by default
        self.assertEqual(hist[0].meta.ip, "203.0.113.•••")

        cur = self._sample_result("2026-12-08T12:00:00", 120.0, 40.0)
        dl_d, ul_d = compute_deltas(cur, hist)
        self.assertAlmostEqual(dl_d, 20.0, places=1)
        self.assertAlmostEqual(ul_d, -20.0, places=1)

    def test_history_cap(self) -> None:
        for i in range(MAX_HISTORY_ENTRIES + 15):
            append_history(self._sample_result(f"2026-12-08T00:{i:04d}", 100.0 + i, 50.0))
        hist = load_history()
        self.assertEqual(len(hist), MAX_HISTORY_ENTRIES)
        self.assertEqual(hist[-1].download_mbps, 100.0 + MAX_HISTORY_ENTRIES + 14)

    def test_export_json_and_markdown(self) -> None:
        res = self._sample_result("2026-12-08T12:00:00", 350.5, 80.2)
        json_p = Path(self._tmpdir.name) / "out.json"
        md_p = Path(self._tmpdir.name) / "out.md"

        export_result(res, json_p, show_ip=False)
        export_result(res, md_p, show_ip=True)

        data = json.loads(json_p.read_text(encoding="utf-8"))
        self.assertEqual(data["meta"]["ip"], "203.0.113.•••")
        self.assertAlmostEqual(data["download"]["mbps"], 350.5)

        md_txt = md_p.read_text(encoding="utf-8")
        self.assertIn("203.0.113.55", md_txt)
        self.assertIn("350.50 Mbps", md_txt)


if __name__ == "__main__":
    unittest.main()
