# KCD2 Character Workshop 0.4.4

Source snapshot for the Windows portable release submitted to Nexus Mods. This repository contains the matching source code, not the compiled release or any Kingdom Come: Deliverance II assets.

## Review and build

- [Build instructions](BUILDING.md)
- [SHA-256 for the submitted ZIP and its two executable files](CHECKSUMS.sha256)
- [License](LICENSE.txt), [third-party notices](third_party.txt), and [AI disclosure](AI_NOTICE.md)

The Workshop reads assets from a local KCD2 installation and exports them to Blender. The portable ZIP includes the GUI and export worker built with PyInstaller. First-run setup can download the pinned Cryengine Converter when it is missing; the downloader checks the expected SHA-256 before use. The converter is not included in the submitted ZIP.
