# Gentoo bootstrap research and Midra prototype boundary

## What the linked Gentoo image is

The URL supplied for Midra points at Gentoo's dated minimal installation CD:

https://distfiles.gentoo.org/releases/amd64/autobuilds/20261206T170153Z/install-amd64-minimal-20261206T170153Z.iso

That ISO is a live installation environment. The installed base system is a
separate Stage 3 tarball. Gentoo's handbook installs a Stage 3 into a mounted
target, then configures Portage, the kernel, fstab, networking, accounts and a
bootloader. Booting the minimal ISO alone does not turn it into the installed
system.

The Gentoo autobuild directory now publishes separate amd64 Stage 3 streams for
OpenRC and systemd. The index currently exposes the 2026-12-13 build at
stage3-amd64-openrc-20261213T170451Z.tar.xz and the same dated systemd stream.
The linked ISO is dated 2026-12-06. For a reproducible build, pin the selected
Stage 3 URL and its matching signature in release metadata rather than
silently tracking a moving latest file.

## Trust and archive handling

Gentoo publishes detached signatures alongside Stage 3 archives. The
prototype requires all three inputs explicitly:

1. the Stage 3 tarball;
2. its matching detached .asc signature;
3. a trusted Gentoo release keyring.

It calls gpgv with that keyring and refuses extraction on any signature failure.
It then rejects absolute paths, parent traversal, absolute links, and links
that escape the extraction root. The extraction target must be empty and
inside the system temporary directory. These constraints intentionally make
the current tool a safe local prototype rather than a disk installer.

The prototype has an online fetch path, but it does not bootstrap a keyring
from the network. It verifies Gentoo's clear-signed
`latest-stage3-amd64-openrc.txt` with the operator-supplied trusted keyring,
strictly accepts one timestamped OpenRC Stage 3 filename and bounded byte
size, then downloads the archive and adjacent `.asc` over HTTPS from
`distfiles.gentoo.org`. It verifies the archive's detached signature using
that same keyring before the existing archive-path checks and plan/extract
boundary. Temporary downloads are removed on success and failure. The
keyring must be established out of band through a reviewed Gentoo trust
procedure; the tool never fetches or imports keys. This layer is not a disk
installer and does not make Midra bootable or selectable in Starmap.

## Pacman syntax compatibility

Portage is the source of truth for package state and dependency resolution.
midra-pacman translates common commands without invoking a shell:

| pacman syntax | Portage plan | Caveat |
|---|---|---|
| -Syu | emaint sync -a, then emerge --ask --update --deep --newuse @world | Gentoo world updates may require USE-flag or config-file decisions |
| -S atom | emerge --ask --oneshot atom | Category/package atoms may be needed for ambiguous names |
| -Ss query | emerge --search query | Search fields differ from pacman |
| -Si atom | emerge --pretend --verbose atom | Portage metadata differs from sync-database metadata |
| -Q / -Qi / -Ql | qlist / equery helpers | These helpers are separate Gentoo packages and may need to be installed |
| -Rns atom | emerge --ask --depclean atom | Portage dependency and world-set semantics differ |

Local Arch package archives, root overrides, cache cleaning, and unknown
switches are refused. Install/update/remove commands remain interactive. This
subset is not a promise that every pacman command has an equivalent in Gentoo;
the interface must explain differences and fail closed.

## Remaining work before Starmap integration

- Choose and document OpenRC or systemd for Midra.
- Decide which desktop, kernel and boot stack Midra supports, and estimate
  source-build time and disk use.
- Implement hardware-aware kernel/firmware and bootloader setup with rollback
  on any failure.
- Design a signed source for Midra-only helpers, Portage configuration and
  Gentoo package metadata before integrating them in SunshineOS.
- Build a real Calamares module that installs into the selected target without
  sharing Arch package state or assumptions.
- Test online/offline gating, signature tampering, malformed tar paths and
  links, interrupted downloads, out-of-space, disk encryption, BIOS/UEFI,
  failed Portage sync, and failure recovery in disposable VMs.
- Only then mark the Starmap Sun selectable. Keep the current entry disabled.

## Sources

- [Gentoo AMD64 Handbook: Installing the system](https://wiki.gentoo.org/wiki/Handbook:AMD64/Installation/Stage)
- [Gentoo amd64 OpenRC Stage 3 autobuilds](https://distfiles.gentoo.org/releases/amd64/autobuilds/current-stage3-amd64-openrc/)
- [Gentoo amd64 systemd Stage 3 autobuilds](https://distfiles.gentoo.org/releases/amd64/autobuilds/current-stage3-amd64-systemd/)
- [Gentoo Stage 3 release-key signatures and checksums](https://distfiles.gentoo.org/releases/amd64/autobuilds/current-stage3-amd64-openrc/)
- [Gentoo portage-utils](https://github.com/gentoo/portage-utils)
- [Gentoo gentoolkit](https://github.com/gentoo/gentoolkit)
