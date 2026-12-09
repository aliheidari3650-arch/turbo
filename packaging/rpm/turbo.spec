%global debug_package %{nil}

Name:           turbo
Version:        1.2.2
Release:        1%{?dist}
Summary:        Modern Ryoku-styled network speedtest desktop app, terminal TUI & CLI

License:        MIT
URL:            https://github.com/aliheidari3650-arch/turbo
BuildArch:      noarch
Source0:        %{name}-%{version}.tar.gz

Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gtk4
Requires:       libadwaita
Provides:       ryoku-speedtest = %{version}-%{release}
Obsoletes:      ryoku-speedtest < 1.1.0-2

%description
TURBO (ryoku-speedtest) — Modern Ryoku-styled desktop GUI & terminal speedtest:
- Native GTK 4 + libadwaita visual desktop app with animated Cairo arc gauges
- Frameless TrueColor terminal TUI with airy Braille download/upload curves
- Multi-stream Cloudflare Speed Test + Custom HTTP / LibreSpeed support
- Real edge RTT ping, jitter, probe loss, and Bufferbloat A+ to F grading
- 4K Stream, Live Stream, Gaming, and Video Calls readiness checks
- Privacy-masked IP dossier, shared history, and JSON/Markdown exports

%prep
%setup -q

%build
# Pure Python package; nothing to compile

%install
rm -rf %{buildroot}

install -d %{buildroot}%{_bindir}
install -m 0755 bin/ryoku-speedtest %{buildroot}%{_bindir}/turbo
install -m 0755 bin/turbo-gui %{buildroot}%{_bindir}/turbo-gui
ln -sf turbo %{buildroot}%{_bindir}/ryoku-speedtest

install -d %{buildroot}/usr/lib/ryoku-speedtest
cp -a ryoku_speedtest %{buildroot}/usr/lib/ryoku-speedtest/
find %{buildroot}/usr/lib/ryoku-speedtest -type d -name '__pycache__' -exec rm -rf {} +

install -d %{buildroot}%{_datadir}/applications
install -m 0644 packaging/desktop/turbo.desktop %{buildroot}%{_datadir}/applications/turbo.desktop

install -d %{buildroot}%{_datadir}/icons/hicolor/scalable/apps
install -m 0644 assets/turbo.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/turbo.svg

%post
update-desktop-database %{_datadir}/applications >/dev/null 2>&1 || true
gtk-update-icon-cache -f -t %{_datadir}/icons/hicolor >/dev/null 2>&1 || true

%postun
update-desktop-database %{_datadir}/applications >/dev/null 2>&1 || true
gtk-update-icon-cache -f -t %{_datadir}/icons/hicolor >/dev/null 2>&1 || true

%files
%license LICENSE
%doc README.md README.fa.md
%{_bindir}/turbo
%{_bindir}/turbo-gui
%{_bindir}/ryoku-speedtest
/usr/lib/ryoku-speedtest/
%{_datadir}/applications/turbo.desktop
%{_datadir}/icons/hicolor/scalable/apps/turbo.svg

%changelog
* Wed Dec 09 2026 aliheidari3650-arch <340947497+aliheidari3650-arch@users.noreply.github.com> - 1.2.2-1
- Fix SIGWINCH self-deadlock during rapid window drag-resizing and center large TUI frames

* Tue Dec 08 2026 aliheidari3650-arch <340947497+aliheidari3650-arch@users.noreply.github.com> - 1.2.1-1
- Make TUI and GTK 4 GUI adapt fluidly to window resizing

* Tue Dec 08 2026 aliheidari3650-arch <340947497+aliheidari3650-arch@users.noreply.github.com> - 1.2.0-1
- Redesign desktop GUI with frameless terminal-matching layout and smoothed Bezier curves

* Tue Dec 08 2026 aliheidari3650-arch <340947497+aliheidari3650-arch@users.noreply.github.com> - 1.1.0-1
- Add native GTK 4 + libadwaita visual desktop app (turbo-gui), SVG icon, and .desktop launcher

* Tue Dec 08 2026 aliheidari3650-arch <340947497+aliheidari3650-arch@users.noreply.github.com> - 1.0.0-1
- Initial release of turbo (ryoku-speedtest v1.0.0)
