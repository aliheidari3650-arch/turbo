"""Offline end-to-end tests using an in-process mock HTTP speedtest server."""

import io
import json
import os
import threading
import tempfile
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ryoku_speedtest.cli import main as cli_main
from ryoku_speedtest.models import TestConfig
from ryoku_speedtest.providers.base import _extract_server_timing_ms
from ryoku_speedtest.providers.cloudflare import CloudflareProvider
from ryoku_speedtest.providers.custom import CustomHttpProvider

_PAYLOAD_256K = b"R" * (256 * 1024)


class _QuietHTTPServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address) -> None:
        return


class _MockSpeedHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/meta":
            colo_obj = {"iata": "BER", "city": "Berlin"} if self.headers.get("Referer") else "BER"
            body = json.dumps(
                {
                    "clientIp": "198.51.100.77",
                    "asn": 64512,
                    "asOrganization": "MockNet",
                    "city": "Berlin",
                    "country": "DE",
                    "colo": colo_obj,
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/__down":
            qs = parse_qs(parsed.query)
            n = int(qs.get("bytes", ["0"])[0])
            n = min(n, 2 * 1024 * 1024)  # cap per request in unit test
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(n))
            self.end_headers()
            sent = 0
            try:
                while sent < n:
                    chunk = _PAYLOAD_256K[: min(len(_PAYLOAD_256K), n - sent)]
                    self.wfile.write(chunk)
                    sent += len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        remaining = length
        try:
            while remaining > 0:
                data = self.rfile.read(min(65_536, remaining))
                if not data:
                    break
                remaining -= len(data)
        except (BrokenPipeError, ConnectionResetError):
            return
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        try:
            self.wfile.write(b"ok")
        except (BrokenPipeError, ConnectionResetError):
            pass


class TestOfflineProviders(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = _QuietHTTPServer(("127.0.0.1", 0), _MockSpeedHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_custom_provider_full_run(self) -> None:
        base = f"http://127.0.0.1:{self.port}"
        provider = CustomHttpProvider(server_url=base)
        cfg = TestConfig(mode="quick", duration_s=0.8, streams=2, ping_count=4, provider="custom", save_history=False)
        res = provider.run_full_test(cfg)

        self.assertEqual(res.meta.isp, "MockNet")
        self.assertEqual(res.meta.ip, "198.51.100.77")
        self.assertGreater(res.download_mbps, 1.0)
        self.assertGreater(res.upload_mbps, 1.0)
        self.assertGreater(res.idle_latency.min_ms, 0.0)
        self.assertIn(res.grade, {"A+", "A", "B", "C", "D", "F"})

    def test_cloudflare_dict_colo_meta(self) -> None:
        base = f"http://127.0.0.1:{self.port}"
        cf = CloudflareProvider(base_url=base)
        meta = cf.fetch_meta(threading.Event())
        self.assertEqual(meta.colo, "BER")
        self.assertEqual(meta.colo_city, "Berlin")
        self.assertEqual(meta.asn, "AS64512")

    def test_cloudflare_real_ping_endpoint_and_server_timing(self) -> None:
        cf = CloudflareProvider()
        self.assertEqual(cf.ping_endpoint().path_prefix, "/cdn-cgi/trace")
        headers = {
            "Server-Timing": 'cfSpeedEdge;dur=7, cfSpeedWorker;dur=25, cfL4;desc="?proto=TCP&rtt=20432"'
        }
        self.assertAlmostEqual(_extract_server_timing_ms(headers), 32.0)

    def test_cli_json_and_simple_against_mock(self) -> None:
        base = f"http://127.0.0.1:{self.port}"
        with tempfile.TemporaryDirectory() as tmpdir:
            old_xdg = os.environ.get("XDG_DATA_HOME")
            os.environ["XDG_DATA_HOME"] = tmpdir
            try:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cli_main(
                        [
                            "--server-url",
                            base,
                            "--mode",
                            "quick",
                            "--streams",
                            "2",
                            "--json",
                        ]
                    )
                self.assertEqual(rc, 0)
                payload = json.loads(buf.getvalue())
                self.assertEqual(payload["meta"]["ip"], "198.51.100.•••")
                self.assertGreater(payload["download"]["mbps"], 0.0)
                self.assertGreater(payload["upload"]["mbps"], 0.0)

                buf2 = io.StringIO()
                with redirect_stdout(buf2):
                    rc2 = cli_main(["--server-url", base, "--mode", "quick", "--simple", "--no-save"])
                self.assertEqual(rc2, 0)
                self.assertIn("TURBO", buf2.getvalue())
            finally:
                if old_xdg is None:
                    os.environ.pop("XDG_DATA_HOME", None)
                else:
                    os.environ["XDG_DATA_HOME"] = old_xdg


if __name__ == "__main__":
    unittest.main()
