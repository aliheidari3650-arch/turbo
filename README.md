[English](README.md) | [فارسی (Persian)](README.fa.md)

# TURBO (`ryoku-speedtest`)

A zero-dependency, **Ryoku-styled** modern network speedtest built for **Ghostty** and any 24-bit TrueColor Linux terminal.

![TURBO Terminal Speedtest](assets/turbo-preview.png)

## Quick Install

### Fedora / RHEL / openSUSE (`dnf`)
```bash
sudo dnf config-manager addrepo --from-repofile=https://aliheidari3650-arch.github.io/turbo/rpm/turbo.repo
sudo dnf install turbo
```

### Debian / Ubuntu / Linux Mint (`apt`)
```bash
echo "deb [trusted=yes] https://aliheidari3650-arch.github.io/turbo/deb ./" | sudo tee /etc/apt/sources.list.d/turbo.list
sudo apt update && sudo apt install turbo
```

### Universal One-Line Installer
```bash
curl -fsSL https://raw.githubusercontent.com/aliheidari3650-arch/turbo/main/install.sh | sudo bash
```

### Direct Package Download (GitHub Releases)
- **Fedora / RHEL (`.rpm`):** [`turbo-1.0.0-1.noarch.rpm`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.0.0/turbo-1.0.0-1.noarch.rpm)
- **Debian / Ubuntu (`.deb`):** [`turbo_1.0.0-1_all.deb`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.0.0/turbo_1.0.0-1_all.deb)
- **Checksums:** [`SHA256SUMS`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.0.0/SHA256SUMS)

## Features
- **Frameless Ryoku TUI:** Clean editorial layout (`\x1b[?2026h` synchronized frames), medium-weight speed digits, hairline rules matching `ryoku-fastfetch`, and live themes (`ryoku`, `jade`, `amber`, `ice`).
- **Airy Braille Waveform:** Real-time 2×4 Unicode Braille chart plotting Download and Upload curves side by side.
- **True Edge Ping & Streaming Checks:** Measures real Cloudflare edge RTT (without Worker delay inflation), jitter, probe loss, **loaded latency / Bufferbloat (`A+` → `F`)**, and workload readiness (**`4K Stream`**, **`Live Stream`**, **`Gaming`**, **`Video Calls`**).
- **Multi-Provider Engine:** Defaults to **Cloudflare Speed Test** and supports **Custom HTTP / LibreSpeed** endpoints (`--server-url`, `--download-url`, `--upload-url`).
- **Privacy-First Dossier:** Masks your public IP (`203.0.113.•••` or `2001:0db8:••••:••••`) by default; press **`i`** or pass `--show-ip` to reveal it.
- **Zero External Dependencies:** Pure Python 3 standard library (`>= 3.10`).

## Usage & CLI Options

```bash
turbo                                 # Launch interactive TURBO TUI (alias: ryoku-speedtest)
turbo --simple                        # Compact one-shot TURBO dossier output
turbo --json                          # Machine-readable JSON output
turbo --history                       # Print recent runs table and sparkline
turbo --mode quick                    # Quick 4s test (also: standard 8s, full 12s)
turbo --single                        # Single HTTP stream instead of multi-stream
turbo --no-upload                     # Skip upload test
turbo --theme jade                    # Theme: ryoku | jade | amber | ice
turbo --show-ip                       # Display unmasked public IP
turbo --export report.md              # Save JSON or Markdown report
turbo --server-url https://your-server.example
```

## Interactive TUI Hotkeys
| Key | Action |
| --- | --- |
| `r` | Re-run speedtest |
| `m` | Cycle mode (`quick` → `standard` → `full`) and re-run |
| `h` | Toggle recent run history view |
| `e` | Export current report to `~/turbo-speedtest-<timestamp>.json` |
| `i` | Toggle public IP masking |
| `t` | Cycle color theme (`ryoku` → `jade` → `amber` → `ice`) |
| `q` | Quit cleanly |

## Build Packages & Run Tests
```bash
# Run offline unit + mock-server tests
python3 -m unittest discover -s tests -t . -v

# Build .rpm, .deb, and SHA256SUMS into dist/
chmod +x packaging/build.sh
./packaging/build.sh
```

## License
Released under the [MIT License](LICENSE).
