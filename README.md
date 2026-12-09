[English](README.md) | [فارسی (Persian)](README.fa.md)

# TURBO (`ryoku-speedtest`)

A modern, **Ryoku-styled** network speedtest — available both as a **native GTK 4 + libadwaita visual desktop app** (`TURBO Speedtest` / `turbo-gui`) and a **frameless 24-bit TrueColor terminal TUI** (`turbo`).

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

### Direct Package Download (GitHub Releases `v1.2.2`)
- **Fedora / RHEL (`.rpm`):** [`turbo-1.2.2-1.noarch.rpm`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.2.2/turbo-1.2.2-1.noarch.rpm)
- **Debian / Ubuntu (`.deb`):** [`turbo_1.2.2-1_all.deb`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.2.2/turbo_1.2.2-1_all.deb)
- **Checksums:** [`SHA256SUMS`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.2.2/SHA256SUMS)

## Features
- **Native Visual Desktop App (`TURBO Speedtest`):** Launch from your GNOME/Linux app grid or run `turbo-gui` / `turbo --gui` for animated Cairo arc gauges, live gradient throughput curves, clickable mode/theme/IP controls, and shared run history.
- **Frameless Ryoku Terminal TUI (`turbo`):** Synchronized rendering (`\x1b[?2026h`) matching **Ryoku Dark** (`#141212` / `#e6dccb` / `#e2342a`), medium-weight speed digits, airy Braille waveform curves, and live themes (`ryoku`, `jade`, `amber`, `ice`).
- **True Edge Ping & Streaming Checks:** Measures real Cloudflare edge RTT (without Worker delay inflation), jitter, probe loss, **loaded latency / Bufferbloat (`A+` → `F`)**, and workload readiness (**`4K Stream`**, **`Live Stream`**, **`Gaming`**, **`Video Calls`**).
- **Multi-Provider Engine:** Defaults to **Cloudflare Speed Test** and supports **Custom HTTP / LibreSpeed** endpoints (`--server-url`, `--download-url`, `--upload-url`).
- **Privacy-First Dossier:** Masks your public IP (`203.0.113.•••` or `2001:0db8:••••:••••`) by default; toggle with **`i`** (or **`IP: Mask`** button in the GUI) or pass `--show-ip`.

## Usage & CLI Options

```bash
turbo-gui                             # Open native GTK 4 visual desktop app (or launch from app menu)
turbo --gui                           # Launch visual desktop app from CLI
turbo                                 # Launch interactive terminal TUI (alias: ryoku-speedtest)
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

## Interactive Terminal Hotkeys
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
# Run offline unit, GUI & mock-server tests
python3 -m unittest discover -s tests -t . -v

# Build .rpm, .deb, and SHA256SUMS into dist/
chmod +x packaging/build.sh
./packaging/build.sh
```

## License
Released under the [MIT License](LICENSE).
