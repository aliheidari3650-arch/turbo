"""Interactive raw-mode TUI controller with lock-free SIGWINCH resize and keyboard hotkeys."""

from __future__ import annotations

import os
import select
import shutil
import signal
import sys
import termios
import threading
import time
import tty
from typing import Callable

from ..models import MODE_ORDER, TestConfig, TestResult
from ..storage import append_history, compute_deltas, export_result, load_history
from .renderer import render_dashboard
from .theme import THEME_ORDER


def _get_term_size() -> tuple[int, int]:
    try:
        ts = os.get_terminal_size(sys.stdout.fileno())
        return ts.columns, ts.lines
    except OSError:
        ts = shutil.get_terminal_size((100, 34))
        return ts.columns, ts.lines


def run_tui(provider_factory: Callable[[TestConfig], object], config: TestConfig) -> int:
    """Launch fullscreen alternate-screen Ryoku speedtest TUI."""
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Interactive TUI requires a TTY. Use --simple or --json for non-interactive runs.", file=sys.stderr)
        return 2

    state_lock = threading.Lock()
    state = {
        "phase": "meta",
        "result": TestResult(
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
            mode=config.mode,
            streams=config.effective_streams(),
        ),
        "history": load_history(),
        "deltas": (None, None),
        "show_history": False,
        "toast": "",
        "error": "",
        "dirty": True,
        "resized": True,
        "running": False,
    }

    quit_event = threading.Event()
    cancel_run = threading.Event()
    worker_thread: threading.Thread | None = None

    # Lock-free self-pipe wakeup: SIGWINCH must never acquire threading locks.
    winch_r, winch_w = os.pipe()
    os.set_blocking(winch_r, False)
    os.set_blocking(winch_w, False)
    resize_flag = [False]

    def on_sigwinch(_signum, _frame) -> None:
        resize_flag[0] = True
        try:
            os.write(winch_w, b"w")
        except OSError:
            pass

    old_winch = signal.signal(signal.SIGWINCH, on_sigwinch)

    def start_run() -> None:
        nonlocal worker_thread
        if worker_thread is not None and worker_thread.is_alive():
            cancel_run.set()
            worker_thread.join(timeout=1.5)
        cancel_run.clear()

        with state_lock:
            state["phase"] = "meta"
            state["result"] = TestResult(
                timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
                mode=config.mode,
                streams=config.effective_streams(),
            )
            state["error"] = ""
            state["toast"] = ""
            state["running"] = True
            state["dirty"] = True

        def worker() -> None:
            try:
                provider = provider_factory(config)

                def on_stage(stage: str, snapshot: TestResult) -> None:
                    with state_lock:
                        state["phase"] = stage
                        state["result"] = snapshot
                        state["dirty"] = True

                final_res = provider.run_full_test(config, cancel_event=cancel_run, on_stage=on_stage)
                if cancel_run.is_set() or quit_event.is_set():
                    return

                with state_lock:
                    hist = state["history"]
                    deltas = compute_deltas(final_res, hist)
                    if config.save_history:
                        hist = append_history(final_res, show_ip=config.show_ip)
                    state["history"] = hist
                    state["deltas"] = deltas
                    state["result"] = final_res
                    state["phase"] = "done"
                    state["running"] = False
                    state["dirty"] = True
            except Exception as exc:
                with state_lock:
                    state["phase"] = "error"
                    state["error"] = str(exc)
                    state["running"] = False
                    state["dirty"] = True

        worker_thread = threading.Thread(target=worker, daemon=True)
        worker_thread.start()

    fd = sys.stdin.fileno()
    old_tty = termios.tcgetattr(fd)
    sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[2J")
    sys.stdout.flush()

    last_size = (0, 0)
    try:
        tty.setcbreak(fd)
        start_run()

        while not quit_event.is_set():
            cur_size = _get_term_size()
            got_winch = resize_flag[0]
            if got_winch or cur_size != last_size:
                resize_flag[0] = False
                last_size = cur_size
                size_changed = True
            else:
                size_changed = False

            snap = None
            with state_lock:
                if size_changed:
                    state["dirty"] = True
                    state["resized"] = True
                if state["dirty"]:
                    snap = (
                        state["result"],
                        state["phase"],
                        state["history"],
                        state["deltas"],
                        state["show_history"],
                        state["toast"],
                        state["error"],
                        state["resized"],
                    )
                    state["dirty"] = False
                    state["resized"] = False

            if snap is not None:
                res, phase, hist, deltas, show_hist, toast, err, clr = snap
                frame = render_dashboard(
                    result=res,
                    config=config,
                    phase=phase,
                    cols=cur_size[0],
                    rows=cur_size[1],
                    history=hist,
                    deltas=deltas,
                    show_history_modal=show_hist,
                    toast_msg=toast,
                    error_msg=err,
                    clear_screen=clr,
                )
                sys.stdout.write(frame)
                sys.stdout.flush()

            try:
                ready, _, _ = select.select([fd, winch_r], [], [], 0.05)
            except InterruptedError:
                continue
            if not ready:
                continue

            if winch_r in ready:
                while True:
                    try:
                        if not os.read(winch_r, 4096):
                            break
                    except (BlockingIOError, InterruptedError, OSError):
                        break

            if fd not in ready:
                continue

            try:
                raw = os.read(fd, 8)
            except InterruptedError:
                continue
            if not raw:
                continue
            ch = raw.decode("utf-8", errors="ignore").lower()

            if "q" in ch or "\x03" in raw.decode("latin1"):
                quit_event.set()
                cancel_run.set()
                break
            elif ch == "r":
                with state_lock:
                    state["show_history"] = False
                    state["resized"] = True
                start_run()
            elif ch == "m":
                cur_idx = MODE_ORDER.index(config.mode) if config.mode in MODE_ORDER else 1
                config.mode = MODE_ORDER[(cur_idx + 1) % len(MODE_ORDER)]
                start_run()
            elif ch == "t":
                cur_idx = THEME_ORDER.index(config.theme) if config.theme in THEME_ORDER else 0
                config.theme = THEME_ORDER[(cur_idx + 1) % len(THEME_ORDER)]
                with state_lock:
                    state["toast"] = f"Theme switched to {config.theme}"
                    state["dirty"] = True
            elif ch == "i":
                config.show_ip = not config.show_ip
                with state_lock:
                    state["toast"] = "Full IP visible" if config.show_ip else "IP masked"
                    state["dirty"] = True
            elif ch == "h":
                with state_lock:
                    state["show_history"] = not state["show_history"]
                    state["resized"] = True
                    state["toast"] = ""
                    state["dirty"] = True
            elif ch == "e":
                with state_lock:
                    res = state["result"]
                stamp = time.strftime("%Y%m%d-%H%M%S")
                out = export_result(res, os.path.join(os.path.expanduser("~"), f"turbo-speedtest-{stamp}.json"), show_ip=config.show_ip)
                with state_lock:
                    state["toast"] = f"Exported report -> {out}"
                    state["dirty"] = True
            elif raw == b"\x1b":
                with state_lock:
                    if state["show_history"]:
                        state["show_history"] = False
                        state["resized"] = True
                        state["dirty"] = True
    except KeyboardInterrupt:
        quit_event.set()
        cancel_run.set()
    finally:
        cancel_run.set()
        if worker_thread is not None and worker_thread.is_alive():
            worker_thread.join(timeout=1.0)
        termios.tcsetattr(fd, termios.TCSADRAIN, old_tty)
        signal.signal(signal.SIGWINCH, old_winch)
        for pfd in (winch_r, winch_w):
            try:
                os.close(pfd)
            except OSError:
                pass
        sys.stdout.write("\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()

    return 0
