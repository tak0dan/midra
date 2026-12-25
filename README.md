[English](README.md) | [Українська](README.uk.md) | [Español](README.es.md) | [Français](README.fr.md)

# Midra

Midra is a beta SunshineOS Sun built on Gentoo. Portage remains the package
manager; midra-pacman is a small compatibility front end for familiar pacman
commands. The Starmap entry is selectable (beta, online-only); an installed system boots to the Plasma login in QEMU, and the installer path (Calamares, GRUB) is still being verified.

This repository contains an early, isolated prototype:

- bin/midra-pacman translates a reviewed subset of pacman syntax into Portage
  argv vectors. It prints a plan by default. --execute is explicit, and
  package changes retain Portage's --ask confirmation.
- bin/midra-stage3 verifies a locally downloaded Stage 3 archive with a
  caller-supplied Gentoo release keyring and signature. It checks paths and
  links before extraction. --extract only works into an empty directory under
  the system temporary directory.

The Stage 3 helper does **not** partition disks, configure a kernel, install a
bootloader, configure a desktop, or produce a bootable system. It is not ready
for Calamares, the Starmap, or an ISO. Nothing here changes the current
SunshineOS installer.

## Requirements

- Python 3.11 or newer
- GNU tar, gpgv, and a Gentoo release keyring established through a trusted
  Gentoo procedure
- On a Gentoo system, Portage (emerge, emaint) and query helpers
  (app-portage/portage-utils for qlist, app-portage/gentoolkit for equery)
  for the corresponding compatibility operations

## Try the pacman syntax without executing it

```sh
bin/midra-pacman pacman -Syu
bin/midra-pacman pacman -S www-client/firefox
bin/midra-pacman pacman -Rns www-client/firefox
```

By default, these print translated command plans. To run a plan on an already
installed Gentoo system, add --execute; Portage still asks before changing
packages. Root/config overrides, local Arch package files, cache-clearing
operations, and unsupported pacman switches fail closed.

## Stage 3 prototype

The helper takes paths supplied by the operator, or can fetch the current
official OpenRC Stage 3 using an already trusted Gentoo keyring:

```sh
bin/midra-stage3 \
  --archive /path/to/stage3-amd64-openrc-DATE.tar.xz \
  --signature /path/to/stage3-amd64-openrc-DATE.tar.xz.asc \
  --keyring /path/to/trusted-gentoo-release-keys.gpg \
  --target /tmp/midra-stage3-root
```

For the network path, use `--fetch-current --keyring ... --target ...` in
place of `--archive` and `--signature`. The clear-signed Gentoo latest pointer
is verified first with that keyring, then the named archive and `.asc` are
downloaded from HTTPS `distfiles.gentoo.org`; the archive signature is checked
with the same keyring before its contents are inspected. Downloads have strict
size, host, filename, and timeout limits and are removed after the command.
No keys are downloaded or added to trust. The trusted keyring must be prepared
out of band through Gentoo's documented trust procedure.

The command verifies and prints a plan. Add --extract only for an empty
temporary target. Do not point this prototype at a disk or installed system.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Tests use fake gpgv/Portage commands and synthetic temporary archives. They
do not download Gentoo artifacts or contact package repositories.

## Research notes

See docs/GENTOO-BOOTSTRAP.md for the distinction between Gentoo's minimal live
ISO and its Stage 3 root filesystem, artifact verification, and the next
implementation gates.
