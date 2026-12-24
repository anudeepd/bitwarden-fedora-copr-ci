# Prebuilt foreign binary: no build-id or debuginfo can be produced, so the
# debug package is disabled. The binary ships as-is from the release RPM.
%global debug_package %{nil}

# NOTE (verified by local rpmbuild of 2026.8.0): %%global debug_package %%{nil}
# is what makes the default ELF-rewriting brp hooks run, not what skips them
# — Fedora's %%__os_install_post gates brp-strip / brp-strip-comment-note on
# %%__debug_package being *undefined*. With them in place every ELF file in
# the bundle gets rewritten (measured: all eleven, e.g. bitwarden-app -528
# bytes, desktop_proxy -252760, libprocess_isolation.so -206256,
# libvulkan.so.1 -1685512, desktop_napi.linux-x64-gnu.node -635776), so the
# packaged payload stops being byte-identical to the upstream RPM.
# brp-strip-lto and brp-strip-static-archive are not gated at all. Empty all
# four so the payload matches the upstream blob bit for bit. Set them to
# %%{nil} rather than %%undefine'ing them: with rpm 6.0.2 %%undefine does not
# mask brp-strip / brp-strip-comment-note (the hooks still ran, while
# %%undefine on the lto one did take effect).
%global __brp_strip %{nil}
%global __brp_strip_comment_note %{nil}
%global __brp_strip_lto %{nil}
%global __brp_strip_static_archive %{nil}

# brp-mangle-shebangs is not an ELF hook but rewrites payload bytes just the
# same, and this repo — unlike equibop — ships a shell script under /opt: the
# /opt/Bitwarden/bitwarden launcher starts with #!/bin/sh, which the hook
# rewrites to #!/usr/bin/sh (+4 bytes), breaking byte-identity on its own (it
# is the only shebang in the payload). Unset it as well.
%global __brp_mangle_shebangs %{nil}

# add-determinism's brp hook (add-det) would regenerate /usr/lib/.build-id
# links from the blob's ELF build-id notes and otherwise normalize the
# payload. The blob must ship byte-identical, so unset the hook.
%undefine __brp_add_determinism

# The bundled Chromium libs under /opt/Bitwarden carry SONAMEs, so the
# dependency generator would advertise them as system providers
# (e.g. libvulkan.so.1). They are private to the bundle (resolved via the
# $ORIGIN RPATH on bitwarden-app, not the system loader path), so suppress
# Provides from /opt.
%global __provides_exclude_from ^/opt/Bitwarden/
# bitwarden-app links the bundled libffmpeg.so (found via its $ORIGIN
# RPATH). Nothing in Fedora provides it, and the bundle satisfies it
# internally, so exclude it. The generated require string carries the arch
# qualifier (libffmpeg.so()(64bit)), hence the prefix match without $.
#
# utf-8-validate ships two prebuilt Node modules:
#   .../utf-8-validate.node       (glibc, the one loaded on Fedora)
#   .../utf-8-validate.musl.node  (musl, never loaded on Fedora)
# The dependency generator scans both and adds
#   libc.musl-x86_64.so.1()(64bit)
# for the musl module. Fedora's musl-libc provides ld-musl-x86_64.so.1, not
# that SONAME, so the require is unsatisfiable and blocks the whole package
# even though the module is dead weight on glibc. Exclude it; the glibc
# module and every other DT_NEEDED entry stay auto-detected.
%global __requires_exclude ^(libffmpeg\.so|libc\.musl)

Name:           bitwarden
Version:        2026.11.2
Release:        %autorelease
Summary:        A secure and free password manager for all of your devices
License:        GPL-3.0-only
URL:            https://bitwarden.com
ExclusiveArch:  x86_64

Source0:        https://github.com/bitwarden/clients/releases/download/desktop-v%{version}/oss-Bitwarden-%{version}-x86_64.rpm
# Upstream prebuilt RPM ships no GPL text (only Electron/Chromium notices
# under /opt). spectool fetches LICENSE_GPL.txt for the exact version being
# packaged from the release tag; a failed fetch fails the build, so the
# packaged license always matches the packaged version. The desktop sources
# default to GPL-3.0 per the repo's LICENSE.txt ("GPL-3.0 unless the header
# specifies another license"; Bitwarden-licensed files live only in
# /bitwarden_license).
Source1:        https://raw.githubusercontent.com/bitwarden/clients/desktop-v%{version}/LICENSE_GPL.txt
# Upstream ships no AppStream metadata at all, so this repo ships a curated
# file under the RDNS id com.bitwarden.desktop (the id Bitwarden itself
# uses; it matches the Icon and StartupWMClass in bitwarden.desktop). CI patches the
# <release> version/date on each new upstream release.
Source2:        com.bitwarden.desktop.metainfo.xml

BuildRequires:  desktop-file-utils
BuildRequires:  appstream
BuildRequires:  cpio

# Runtime-only deps the ELF dependency generator cannot see. Everything
# linked (gtk3, nss, cups, alsa, at-spi2, dbus, ...) is auto-detected from
# DT_NEEDED and deliberately not duplicated here:
# - xdg-utils: the app shells out to xdg-open/xdg-settings.
# - libnotify, libXScrnSaver: declared by the upstream RPM; not in any
#   DT_NEEDED (loaded indirectly), kept at parity so notifications and idle
#   detection behave as upstream ships them.
# - (libXtst or libXtst6), (libuuid or libuuid1): upstream-declared with
#   distro alternatives; Fedora satisfies them via libXtst and libuuid.
Requires:       xdg-utils
Requires:       libnotify
Requires:       libXScrnSaver
Requires:       (libXtst or libXtst6)
Requires:       (libuuid or libuuid1)

%description
Bitwarden is a secure and free password manager for all of your devices.
Store, share and sync logins, cards and identities with end-to-end
encryption. This package rewraps the upstream prebuilt Linux RPM for
Fedora (COPR only).

%prep
rpm2cpio %{SOURCE0} | cpio -idmu
cp %{SOURCE1} LICENSE_GPL.txt

%build
# Nothing to compile: the prebuilt upstream binary is unpacked in %%prep.
# The section exists so rpm's build hooks (e.g. macro-injected steps) run.

%install
cp -a opt %{buildroot}/
cp -a usr %{buildroot}/
# Upstream's 2026.11.0 RPM ships most of the /opt payload as 0666/0777 (a
# build umask regression). Normalize the modes so the package installs no
# world-writable file; the contents stay byte-identical to the upstream RPM.
find %{buildroot}/opt -type d -exec chmod 0755 {} +
find %{buildroot}/opt -type f -perm /111 -exec chmod 0755 {} +
find %{buildroot}/opt -type f ! -perm /111 -exec chmod 0644 {} +
install -Dm0644 %{SOURCE2} %{buildroot}%{_metainfodir}/com.bitwarden.desktop.metainfo.xml
# Upstream ships no /usr/bin entry (Exec= points at /opt directly). Add one
# symlink so `bitwarden` is on PATH. Safe by upstream's own design: the
# /opt/Bitwarden/bitwarden wrapper resolves `readlink -f "$0"` ("might be
# behind symlink") and execs the Electron binary by absolute path, so
# launching via the symlink behaves identically. The blob itself is
# untouched; this symlink is the single documented delta.
install -d %{buildroot}%{_bindir}
ln -s /opt/Bitwarden/bitwarden %{buildroot}%{_bindir}/bitwarden

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/bitwarden.desktop
appstreamcli validate --no-net %{buildroot}%{_metainfodir}/com.bitwarden.desktop.metainfo.xml

%post
# The packaged chrome-sandbox is 0755 and uses user namespaces. Mirror
# upstream's post-install handling: only switch to a SUID sandbox on systems
# where user namespaces are unavailable. The file content is untouched.
if [ -L /proc/self/ns/user ] && unshare --user true 2>/dev/null; then
    chmod 0755 /opt/Bitwarden/chrome-sandbox || true
else
    chmod 4755 /opt/Bitwarden/chrome-sandbox || true
fi

%files
%license LICENSE_GPL.txt
%{_bindir}/bitwarden
/opt/Bitwarden/
%{_datadir}/applications/bitwarden.desktop
%{_datadir}/icons/hicolor/*/apps/bitwarden.png
%{_metainfodir}/com.bitwarden.desktop.metainfo.xml
# Release is %%autorelease. COPR builds this repo from an uploaded SRPM, where
# rpm's plain %%autorelease fallback applies: the release is a literal 1 plus
# the chroot's dist tag, NOT the changelog entry count (verified against the
# published builds: iloader's 2.3.3-1 was built from a spec with three
# changelog entries, and the only unique NVRs any of these projects ever
# published came from the CI's force_build path). A %%changelog entry therefore
# documents a spec change but does not on its own give an already-built
# upstream version a new NVR — publish it with the force_build workflow input,
# which rewrites Release to %%{autorelease}.f<run_id> (a unique, higher
# release), exactly as the earlier forced builds in these projects did.

%changelog
* Sat Nov 21 2026 Anudeep D <anudeepd2@gmail.com> - 2026.11.2-1
- Follow upstream's 2026.11.0 release asset rename: the open-source build is
  published as oss-Bitwarden-*.rpm with oss-latest-linux.yml metadata
- Normalize the 0666/0777 file modes in upstream's 2026.11.0 payload to
  0644/0755; the contents stay byte-identical
- Drop rpmlint filters for the jszip and bufferutil sources that upstream no
  longer unpacks under /opt
* Sat Nov 07 2026 Anudeep D <anudeepd2@gmail.com> - 2026.8.0-3
- Exclude the auto-generated libc.musl-x86_64.so.1 requirement from the
  bundled utf-8-validate.musl.node prebuild: Fedora loads the glibc module,
  and musl-libc does not provide that SONAME, so the require made the
  package uninstallable (seen with 2026.10.4)
- Mirror upstream's chrome-sandbox handling in the post-install scriptlet:
  keep 0755 when user namespaces work, use 4755 only when they do not
* Sat Sep 12 2026 Anudeep D <anudeepd2@gmail.com> - 2026.8.0-2
- Keep the packaged payload byte-identical: unset Fedora's ELF-rewriting brp
  hooks (brp-strip, brp-strip-comment-note, brp-strip-lto,
  brp-strip-static-archive) which drop .comment from every bundled binary
- Also unset brp-mangle-shebangs: it rewrote the bundle's
  /opt/Bitwarden/bitwarden launcher from #!/bin/sh to #!/usr/bin/sh
* Sun Sep 06 2026 Anudeep D <anudeepd2@gmail.com> - 2026.8.0-1
- Initial Fedora repackaging of upstream prebuilt RPM
