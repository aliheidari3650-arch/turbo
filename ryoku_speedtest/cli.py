"""CLI entrypoint for ryoku-speedtest."""

from __future__ import annotations

import argparse
import json
import sys
import threading

from . import __version__
from .metrics import mask_ip
from .models import MODE_ORDER, TestConfig
from .providers import CloudflareProvider, CustomHttpProvider
from .storage import append_history, compute_deltas, export_result, load_history
from .tui import render_history_cli, render_simple, run_tui
from .tui.theme import THEME_ORDER


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="turbo",
        description="TURBO (ryoku-speedtest) — Modern Ryoku-styled terminal network speedtest.",
    )
    p.add_argument("--version", action="version", version=f"turbo {__version__} (ryoku-speedtest)")
    p.add_argument("--gui", action="store_true", help="Launch native GTK 4 + libadwaita visual desktop app")
    p.add_argument("--simple", action="store_true", help="Print compact one-shot Ryoku dossier instead of interactive TUI")
    p.add_argument("--json", action="store_true", help="Run non-interactively and print JSON output")
    p.add_argument("--history", action="store_true", help="Show saved speedtest history table and exit")
    p.add_argument("--mode", choices=MODE_ORDER, default="standard", help="Test preset: quick (4s), standard (8s), or full (12s)")
    p.add_argument("--streams", type=int, default=None, help="Override parallel transfer stream count")
    p.add_argument("--single", action="store_true", help="Use single HTTP stream instead of multi-stream")
    p.add_argument("--no-upload", action="store_true", help="Skip upload phase")
    p.add_argument("--provider", choices=["cloudflare", "custom"], default="cloudflare", help="Speedtest provider backend")
    p.add_argument("--server-url", default=None, help="Base URL for custom / LibreSpeed-compatible server")
    p.add_argument("--download-url", default=None, help="Explicit download URL for custom provider")
    p.add_argument("--upload-url", default=None, help="Explicit upload URL for custom provider")
    p.add_argument("--ping-url", default=None, help="Explicit ping URL for custom provider")
    p.add_argument("--theme", choices=THEME_ORDER, default="ryoku", help="Color theme preset")
    p.add_argument("--show-ip", action="store_true", help="Show unmasked public IP address")
    p.add_argument("--export", metavar="PATH", default=None, help="Export test result to .json or .md file")
    p.add_argument("--no-save", action="store_true", help="Do not save this run to local history")
    return p


def create_provider(config: TestConfig):
    if config.provider == "custom" or config.server_url or config.download_url or config.upload_url:
        return CustomHttpProvider(
            server_url=config.server_url,
            download_url=config.download_url,
            upload_url=config.upload_url,
            ping_url=config.ping_url,
        )
    return CloudflareProvider()


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.history:
        history = load_history()
        sys.stdout.write(render_history_cli(history, theme_name=args.theme))
        return 0

    provider_name = "custom" if (args.server_url or args.download_url or args.upload_url) else args.provider
    config = TestConfig(
        mode=args.mode,
        streams=args.streams,
        provider=provider_name,
        server_url=args.server_url,
        download_url=args.download_url,
        upload_url=args.upload_url,
        ping_url=args.ping_url,
        no_upload=args.no_upload,
        single=args.single,
        theme=args.theme,
        show_ip=args.show_ip,
        save_history=not args.no_save,
    )

    if args.gui:
        try:
            from .gui import launch_gui
        except Exception as exc:
            print(
                f"GTK 4 / libadwaita desktop GUI unavailable ({exc}).\n"
                "Install python3-gobject + gtk4 + libadwaita (Fedora) or python3-gi + gir1.2-gtk-4.0 + gir1.2-adw-1 (Debian/Ubuntu), or run 'turbo' in terminal.",
                file=sys.stderr,
            )
            return 2
        return launch_gui(config)

    if args.json or args.simple or not sys.stdout.isatty():
        provider = create_provider(config)
        cancel = threading.Event()
        if args.simple and sys.stderr.isatty():
            sys.stderr.write("Running Ryoku Speedtest...\r")
            sys.stderr.flush()

        result = provider.run_full_test(config, cancel_event=cancel)
        history = load_history()
        deltas = compute_deltas(result, history)
        if config.save_history:
            append_history(result, show_ip=config.show_ip)

        if args.export:
            export_result(result, args.export, show_ip=config.show_ip)

        if args.simple and sys.stderr.isatty():
            sys.stderr.write(" " * 32 + "\r")
            sys.stderr.flush()

        if args.json:
            ip_fn = None if config.show_ip else mask_ip
            print(json.dumps(result.to_dict(mask_ip_fn=ip_fn), indent=2))
        else:
            sys.stdout.write(render_simple(result, config, deltas=deltas))
        return 0

    return run_tui(create_provider, config)
