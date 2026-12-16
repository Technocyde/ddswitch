# DDSwitch v0.1.0

DDSwitch is a drag-and-drop converter for PNG, ASTC DDS, and supported BNTX
textures.

- Convert PNG to and from 2D ASTC 5×5 DDS in UNORM or sRGB. PNG to DDS supports
  optional mipmaps and RGBA channel mapping.
- Extract the base mip from BNTX or BNTX.ZS to PNG. Replace a texture with a
  PNG of matching dimensions while preserving its mip chain, channel
  selectors, and container layout.
- Use native Wayland or X11. The Linux archive includes the ASTC encoder,
  SVG icon, and an optional user-level application menu installer.

## Install on Linux x86-64

Download `ddswitch-v0.1.0-linux-x86_64.tar.gz` and its matching `.sha256` file.
From the download directory, run:

```sh
sha256sum -c ddswitch-v0.1.0-linux-x86_64.tar.gz.sha256
tar -xzf ddswitch-v0.1.0-linux-x86_64.tar.gz
./ddswitch/ddswitch
```

Keep the extracted files together. Run `./ddswitch/install-user.sh` to add or
update the desktop menu entry. Allow access to the system graphics libraries.
X11 and XWayland require the system XCB cursor library.

The AppImage is also available. Mark it executable before launching. Use
`--install-desktop` to register its SVG icon and launcher. On hosts without
FUSE, use `--appimage-extract-and-run`.

## Install on Windows x86-64

Extract `ddswitch-v0.1.0-windows-x86_64.zip` and open
`DDSwitch\DDSwitch.exe`. Keep the extracted files together. Python and an
installer are unnecessary. Compare the ZIP's SHA-256 with the accompanying
checksum using PowerShell's `Get-FileHash -Algorithm SHA256`.

## Known limitations

- The measured minimum glibc version is **2.34**, based on the highest glibc
  symbol version required by the bundled ELF files. Startup was verified on
  KDE Plasma Wayland and XWayland on the test system. Other distributions
  were untested.
- The Windows build is unsigned. Startup and DDS/BNTX conversions passed
  under Wine. Native Windows startup, console behavior and Explorer icon
  rendering still need verification.
- BNTX support is limited to a single 2D ASTC 5×5 Orin texture with block
  height 1. Replacement rejects repeated nonconstant channel selectors.
  Place required Zstandard dictionaries in a directory selected in Settings.
- ASTC compression is lossy and uses 8-bit samples.

The archive includes third-party notices and LGPL replacement instructions
in `_internal/licenses/corresponding-source.md`. The matching sources are
available from Qt. [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz) · [Qt for Python 6.12.1](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz)
