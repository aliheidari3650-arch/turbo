"""Tests for metric calculations, bufferbloat grading, and IP masking."""

import unittest

from ryoku_speedtest.metrics import (
    compute_bufferbloat_grade,
    compute_latency_stats,
    compute_quality_badges,
    compute_sustained_mbps,
    mask_ip,
)
from ryoku_speedtest.models import SpeedSample


class TestMetrics(unittest.TestCase):
    def test_latency_stats(self) -> None:
        stats = compute_latency_stats([10.0, 12.0, 14.0, 20.0], total_probes=5)
        self.assertEqual(stats.total_probes, 5)
        self.assertAlmostEqual(stats.min_ms, 10.0)
        self.assertAlmostEqual(stats.median_ms, 13.0)
        self.assertAlmostEqual(stats.p95_ms, 20.0)
        # |12-10|=2, |14-12|=2, |20-14|=6 => mean = 10/3
        self.assertAlmostEqual(stats.jitter_ms, 10.0 / 3.0, places=2)
        self.assertAlmostEqual(stats.loss_pct, 20.0, places=2)

    def test_sustained_mbps_trims_slow_start(self) -> None:
        # 1.0s at 10 Mbps (1.25 MB), then steady 200 Mbps (25 MB/s) over 1s..4s
        samples = [
            SpeedSample("download", 0.2, 8.0, 200_000),
            SpeedSample("download", 0.6, 12.0, 800_000),
            SpeedSample("download", 1.0, 200.0, 1_250_000),
            SpeedSample("download", 2.0, 200.0, 26_250_000),
            SpeedSample("download", 3.0, 210.0, 51_250_000),
            SpeedSample("download", 4.0, 200.0, 76_250_000),
        ]
        sustained, peak = compute_sustained_mbps(samples, warmup_ratio=0.2)
        self.assertAlmostEqual(peak, 210.0)
        # Between t=1.0 (1.25 MB) and t=4.0 (76.25 MB): 75 MB / 3s = 25 MB/s = 200 Mbps
        self.assertAlmostEqual(sustained, 200.0, places=1)

    def test_bufferbloat_grades(self) -> None:
        cases = [
            (15.0, 18.0, 19.0, "A+"),
            (15.0, 25.0, 20.0, "A"),
            (15.0, 40.0, 20.0, "B"),
            (15.0, 60.0, 20.0, "C"),
            (15.0, 95.0, 20.0, "D"),
            (15.0, 150.0, 20.0, "F"),
        ]
        for idle, dl_l, ul_l, expected in cases:
            grade, _ = compute_bufferbloat_grade(idle, dl_l, ul_l)
            self.assertEqual(grade, expected)

    def test_mask_ip(self) -> None:
        self.assertEqual(mask_ip("203.0.113.42"), "203.0.113.•••")
        self.assertEqual(mask_ip("2001:db8::1"), "2001:0db8:••••:••••")
        self.assertEqual(mask_ip("—"), "—")

    def test_quality_badges(self) -> None:
        badges = dict(compute_quality_badges(120.0, 25.0, 18.0, 4.0))
        self.assertTrue(badges["4K Stream"])
        self.assertTrue(badges["Live Stream"])
        self.assertTrue(badges["Gaming"])
        self.assertTrue(badges["Video Calls"])

        low_up = dict(compute_quality_badges(120.0, 5.0, 18.0, 4.0))
        self.assertTrue(low_up["4K Stream"])
        self.assertFalse(low_up["Live Stream"])


if __name__ == "__main__":
    unittest.main()
