%global debug_package %{nil}

Name:           turbo
Version:        1.0.0
Release:        1%{?dist}
Summary:        Modern Ryoku-styled terminal network speedtest TUI & CLI (Cloudflare & Custom HTTP)

License:        MIT
URL:            https://github.com/aliheidari3650-arch/turbo
BuildArch:      noarch
Source0:        %{name}-%{version}.tar.gz

Requires:       python3 >= 3.10
Provides:       ryoku-speedtest = %{version}-%{release}
Obsoletes:      ryoku-speedtest < 1.0.0-2

%description
TURBO (ryoku-speedtest) — Modern, zero-dependency Ryoku-styled terminal speedtest:
- Frameless TrueColor ANSI interactive TUI with airy Braille download/upload curves
- Multi-stream Cloudflare Speed Test + Custom HTTP / LibreSpeed support
- Real edge RTT ping, jitter, probe loss, and Bufferbloat A+ to F grading
- 4K Stream, Live Stream, Gaming, and Video Calls readiness checks
- Privacy-masked IP dossier, local run history, and JSON/Markdown exports

%prep
%setup -q

%build
# Pure Python package; nothing to compile

%install
rm -rf %{buildroot}

install -d %{buildroot}%{_bindir}
install -m 0755 bin/ryoku-speedtest %{buildroot}%{_bindir}/turbo
ln -sf turbo %{buildroot}%{_bindir}/ryoku-speedtest

install -d %{buildroot}/usr/lib/ryoku-speedtest
cp -a ryoku_speedtest %{buildroot}/usr/lib/ryoku-speedtest/
find %{buildroot}/usr/lib/ryoku-speedtest -type d -name '__pycache__' -exec rm -rf {} +

%files
%license LICENSE
%doc README.md README.fa.md
%{_bindir}/turbo
%{_bindir}/ryoku-speedtest
/usr/lib/ryoku-speedtest/

%changelog
* Tue Dec 08 2026 aliheidari3650-arch <340947497+aliheidari3650-arch@users.noreply.github.com> - 1.0.0-1
- Initial release of turbo (ryoku-speedtest v1.0.0)
