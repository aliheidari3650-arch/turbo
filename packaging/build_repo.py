#!/usr/bin/env python3
"""Generate static DNF (RPM) and APT (DEB) repositories in ./site/ for GitHub Pages."""

from __future__ import annotations

import gzip
import hashlib
import os
import shutil
import subprocess
import time
from pathlib import Path
from xml.sax.saxutils import escape

ROOT_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT_DIR / "dist"
SITE_DIR = ROOT_DIR / "site"
BASE_URL = "https://aliheidari3650-arch.github.io/turbo"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def md5_file(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def sha1_file(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def gzip_deterministic(raw: bytes) -> bytes:
    return gzip.compress(raw, mtime=0)


def run_cmd(args: list[str]) -> str:
    return subprocess.check_output(args, text=True).strip()


def build_rpm_repo(rpm_path: Path, rpm_dir: Path) -> None:
    rpm_dir.mkdir(parents=True, exist_ok=True)
    repodata = rpm_dir / "repodata"
    repodata.mkdir(parents=True, exist_ok=True)

    dest_rpm = rpm_dir / rpm_path.name
    shutil.copy2(rpm_path, dest_rpm)

    pkg_sha = sha256_file(dest_rpm)
    pkg_size = dest_rpm.stat().st_size

    qf = (
        "%{NAME}\\t%{EPOCH}\\t%{VERSION}\\t%{RELEASE}\\t%{ARCH}\\t"
        "%{SUMMARY}\\t%{URL}\\t%{LICENSE}\\t%{VENDOR}\\t"
        "%{GROUP}\\t%{BUILDTIME}\\t%{SIZE}\\t%{ARCHIVESIZE}\\t%{SOURCERPM}"
    )
    meta_raw = run_cmd(["rpm", "-qp", "--qf", qf, str(dest_rpm)])
    (
        name,
        epoch,
        ver,
        rel,
        arch,
        summary,
        url,
        lic,
        vendor,
        group,
        buildtime,
        installed_size,
        archive_size,
        sourcerpm,
    ) = meta_raw.split("\t", 13)
    desc = run_cmd(["rpm", "-qp", "--qf", "%{DESCRIPTION}", str(dest_rpm)])

    epoch_num = "0" if epoch in ("(none)", "") else epoch
    vendor_str = "" if vendor == "(none)" else vendor
    group_str = "Unspecified" if group == "(none)" else group
    file_mtime = str(int(dest_rpm.stat().st_mtime))

    files = [ln for ln in run_cmd(["rpm", "-qpl", str(dest_rpm)]).splitlines() if ln.strip()]
    dirs_set: set[str] = set()
    file_entries: list[tuple[str, bool]] = []
    for fpath in files:
        # Mark directories by inspecting rpm -qp --qf '[%{FILENAMES}\t%{FILEMODES}\n]'
        file_entries.append((fpath, False))
        parent = str(Path(fpath).parent)
        if parent and parent != "/":
            dirs_set.add(parent)

    mode_lines = run_cmd(["rpm", "-qp", "--qf", "[%{FILENAMES}\\t%{FILEMODES}\\n]", str(dest_rpm)]).splitlines()
    mode_map: dict[str, int] = {}
    for mln in mode_lines:
        if "\t" in mln:
            fp, md = mln.split("\t", 1)
            try:
                mode_map[fp] = int(md)
            except ValueError:
                pass

    # Query provides & requires cleanly
    provides_raw = run_cmd(["rpm", "-qp", "--provides", str(dest_rpm)]).splitlines()
    requires_raw = run_cmd(["rpm", "-qp", "--requires", str(dest_rpm)]).splitlines()
    obsoletes_raw = run_cmd(["rpm", "-qp", "--obsoletes", str(dest_rpm)]).splitlines()

    def parse_dep(line: str) -> tuple[str, str | None, str | None, str | None]:
        parts = line.strip().split()
        if not parts:
            return ("", None, None, None)
        dep_name = parts[0]
        if len(parts) >= 3 and parts[1] in ("=", ">=", "<=", ">", "<"):
            op_map = {"=": "EQ", ">=": "GE", "<=": "LE", ">": "GT", "<": "LT"}
            ver_part = parts[2]
            if "-" in ver_part:
                v_p, r_p = ver_part.split("-", 1)
                return (dep_name, op_map[parts[1]], v_p, r_p)
            return (dep_name, op_map[parts[1]], ver_part, None)
        return (dep_name, None, None, None)

    def format_entries(lines: list[str]) -> str:
        out = []
        for ln in lines:
            dname, flags, dv, dr = parse_dep(ln)
            if not dname:
                continue
            attrs = f'name="{escape(dname)}"'
            if flags and dv:
                attrs += f' flags="{flags}" epoch="0" ver="{escape(dv)}"'
                if dr:
                    attrs += f' rel="{escape(dr)}"'
            out.append(f"      <rpm:entry {attrs}/>")
        return "\n".join(out)

    file_xml_lines = []
    for fpath in files:
        mode = mode_map.get(fpath, 0o100644)
        is_dir = (mode & 0o040000) == 0o040000
        if is_dir:
            file_xml_lines.append(f'    <file type="dir">{escape(fpath)}</file>')
        else:
            file_xml_lines.append(f"    <file>{escape(fpath)}</file>")

    primary_files_xml = []
    for fpath in files:
        mode = mode_map.get(fpath, 0o100644)
        is_dir = (mode & 0o040000) == 0o040000
        if is_dir:
            primary_files_xml.append(f'      <file type="dir">{escape(fpath)}</file>')
        else:
            primary_files_xml.append(f"      <file>{escape(fpath)}</file>")

    primary_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<metadata xmlns="http://linux.duke.edu/metadata/common" xmlns:rpm="http://linux.duke.edu/metadata/rpm" packages="1">
<package type="rpm">
  <name>{escape(name)}</name>
  <arch>{escape(arch)}</arch>
  <version epoch="{escape(epoch_num)}" ver="{escape(ver)}" rel="{escape(rel)}"/>
  <checksum type="sha256" pkgid="YES">{pkg_sha}</checksum>
  <summary>{escape(summary)}</summary>
  <description>{escape(desc)}</description>
  <packager>{escape(vendor_str)}</packager>
  <url>{escape(url)}</url>
  <time file="{file_mtime}" build="{escape(buildtime)}"/>
  <size package="{pkg_size}" installed="{escape(installed_size)}" archive="{escape(archive_size)}"/>
  <location href="{escape(dest_rpm.name)}"/>
  <format>
    <rpm:license>{escape(lic)}</rpm:license>
    <rpm:vendor>{escape(vendor_str)}</rpm:vendor>
    <rpm:group>{escape(group_str)}</rpm:group>
    <rpm:buildhost>github-pages</rpm:buildhost>
    <rpm:sourcerpm>{escape(sourcerpm)}</rpm:sourcerpm>
    <rpm:provides>
{format_entries(provides_raw)}
    </rpm:provides>
    <rpm:requires>
{format_entries(requires_raw)}
    </rpm:requires>
    <rpm:obsoletes>
{format_entries(obsoletes_raw)}
    </rpm:obsoletes>
{chr(10).join(primary_files_xml)}
  </format>
</package>
</metadata>
""".encode("utf-8")

    filelists_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<filelists xmlns="http://linux.duke.edu/metadata/filelists" packages="1">
<package pkgid="{pkg_sha}" name="{escape(name)}" arch="{escape(arch)}">
  <version epoch="{escape(epoch_num)}" ver="{escape(ver)}" rel="{escape(rel)}"/>
{chr(10).join(file_xml_lines)}
</package>
</filelists>
""".encode("utf-8")

    other_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<otherdata xmlns="http://linux.duke.edu/metadata/other" packages="1">
<package pkgid="{pkg_sha}" name="{escape(name)}" arch="{escape(arch)}">
  <version epoch="{escape(epoch_num)}" ver="{escape(ver)}" rel="{escape(rel)}"/>
</package>
</otherdata>
""".encode("utf-8")

    ts = str(int(time.time()))
    data_entries = []
    for dtype, raw_bytes, fname in [
        ("primary", primary_xml, "primary.xml.gz"),
        ("filelists", filelists_xml, "filelists.xml.gz"),
        ("other", other_xml, "other.xml.gz"),
    ]:
        gz_bytes = gzip_deterministic(raw_bytes)
        (repodata / fname).write_bytes(gz_bytes)
        data_entries.append(
            f"""  <data type="{dtype}">
    <checksum type="sha256">{sha256_bytes(gz_bytes)}</checksum>
    <open-checksum type="sha256">{sha256_bytes(raw_bytes)}</open-checksum>
    <location href="repodata/{fname}"/>
    <timestamp>{ts}</timestamp>
    <size>{len(gz_bytes)}</size>
    <open-size>{len(raw_bytes)}</open-size>
  </data>"""
        )

    repomd_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<repomd xmlns="http://linux.duke.edu/metadata/repo" xmlns:rpm="http://linux.duke.edu/metadata/rpm">
  <revision>{ts}</revision>
{chr(10).join(data_entries)}
</repomd>
""".encode("utf-8")
    (repodata / "repomd.xml").write_bytes(repomd_xml)

    (rpm_dir / "turbo.repo").write_text(
        f"""[turbo]
name=TURBO Speedtest Repository
baseurl={BASE_URL}/rpm
enabled=1
gpgcheck=0
repo_gpgcheck=0
""",
        encoding="utf-8",
    )


def build_deb_repo(deb_path: Path, deb_dir: Path) -> None:
    deb_dir.mkdir(parents=True, exist_ok=True)
    dest_deb = deb_dir / deb_path.name
    shutil.copy2(deb_path, dest_deb)

    control_txt = run_cmd(["dpkg-deb", "--field", str(dest_deb)])
    stanza_lines = [control_txt.rstrip()]
    stanza_lines.append(f"Filename: ./{dest_deb.name}")
    stanza_lines.append(f"Size: {dest_deb.stat().st_size}")
    stanza_lines.append(f"MD5sum: {md5_file(dest_deb)}")
    stanza_lines.append(f"SHA1: {sha1_file(dest_deb)}")
    stanza_lines.append(f"SHA256: {sha256_file(dest_deb)}")
    packages_bytes = ("\n".join(stanza_lines) + "\n\n").encode("utf-8")

    (deb_dir / "Packages").write_bytes(packages_bytes)
    packages_gz = gzip_deterministic(packages_bytes)
    (deb_dir / "Packages.gz").write_bytes(packages_gz)

    date_str = time.strftime("%a, %d %b %Y %H:%M:%S +0000", time.gmtime())
    release_txt = f"""Origin: TURBO
Label: TURBO
Suite: stable
Codename: turbo
Date: {date_str}
Architectures: all
Description: TURBO Speedtest APT Repository
MD5Sum:
 {hashlib.md5(packages_bytes).hexdigest()} {len(packages_bytes):16d} Packages
 {hashlib.md5(packages_gz).hexdigest()} {len(packages_gz):16d} Packages.gz
SHA256:
 {sha256_bytes(packages_bytes)} {len(packages_bytes):16d} Packages
 {sha256_bytes(packages_gz)} {len(packages_gz):16d} Packages.gz
"""
    (deb_dir / "Release").write_text(release_txt, encoding="utf-8")
    (deb_dir / "turbo.list").write_text(
        f"deb [trusted=yes] {BASE_URL}/deb ./\n", encoding="utf-8"
    )


def build_index(site_dir: Path) -> None:
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>TURBO — Ryoku Speedtest Repository</title>
  <style>
    body {{ background:#141212; color:#e6dccb; font-family:monospace; max-width:760px; margin:48px auto; padding:0 20px; line-height:1.6; }}
    h1 {{ color:#f3ede1; }}
    .dot {{ color:#e2342a; }}
    pre {{ background:#1d1918; border:1px solid #3a2e24; border-radius:8px; padding:14px; overflow-x:auto; color:#f3ede1; }}
    a {{ color:#73C1CF; }}
  </style>
</head>
<body>
  <h1><span class="dot">■</span> TURBO · 力 — DNF &amp; APT Package Repository</h1>
  <p>Install <strong>turbo</strong> directly from your Linux terminal:</p>
  <h3>Fedora / RHEL / DNF</h3>
  <pre>sudo dnf config-manager addrepo --from-repofile={BASE_URL}/rpm/turbo.repo
sudo dnf install turbo</pre>
  <h3>Debian / Ubuntu / Linux Mint (APT)</h3>
  <pre>echo "deb [trusted=yes] {BASE_URL}/deb ./" | sudo tee /etc/apt/sources.list.d/turbo.list
sudo apt update &amp;&amp; sudo apt install turbo</pre>
  <h3>Universal One-Line Installer</h3>
  <pre>curl -fsSL https://raw.githubusercontent.com/aliheidari3650-arch/turbo/main/install.sh | sudo bash</pre>
  <p>Source &amp; releases: <a href="https://github.com/aliheidari3650-arch/turbo">github.com/aliheidari3650-arch/turbo</a></p>
</body>
</html>
"""
    (site_dir / "index.html").write_text(html, encoding="utf-8")


def main() -> None:
    rpm_files = sorted(DIST_DIR.glob("*.rpm"))
    deb_files = sorted(DIST_DIR.glob("*.deb"))
    if not rpm_files or not deb_files:
        raise SystemExit("Run packaging/build.sh first so dist/ contains .rpm and .deb packages.")

    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")

    build_rpm_repo(rpm_files[0], SITE_DIR / "rpm")
    build_deb_repo(deb_files[0], SITE_DIR / "deb")
    build_index(SITE_DIR)
    print(f"Generated RPM & APT repositories in {SITE_DIR}")


if __name__ == "__main__":
    main()
