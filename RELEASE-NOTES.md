# DDSwitch v0.2.1

DDSwitch v0.2.1 makes it easier to choose a DDS format, open textures and follow batch conversions. It keeps the same 40 DDS formats and Switch BNTX workflows as v0.2.0.

## What’s new

- The compact interface follows your desktop appearance with **Midnight Gold** and **Pistachio Latte**. It uses system colours when Qt detects high contrast.
- Choose from nine DDS format families. Block size and UNORM/sRGB options appear where applicable. Switching between compatible families keeps the encoding and returning to ASTC restores the last block size in the session.
- Drop files anywhere on the window, click the drop area or use **File → Open** (**Ctrl+O**). The drop area highlights valid inputs.
- Navigate by keyboard with visible focus, labelled controls and **Enter** or **Space** to browse from the drop area.
- Expand **Channel mapping** to adjust RGBA outputs or reset them together. Contextual tips explain encoding, block size and other options.
- Inline feedback shows saved files, batch totals, skips and failures. Oversized PNGs are reported individually so the batch can continue. Interrupted files no longer count as successful conversions. Open **Details…** to review errors.

## Downloads

| Platform | Package | Size | SHA-256 |
| --- | --- | ---: | --- |
| Linux x86-64 | [AppImage](https://github.com/Technocyde/ddswitch/releases/download/v0.2.1/ddswitch-v0.2.1-linux-x86_64.AppImage) | 41.98 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.2.1/ddswitch-v0.2.1-linux-x86_64.AppImage.sha256) |
| Linux x86-64 | [Portable TAR.GZ](https://github.com/Technocyde/ddswitch/releases/download/v0.2.1/ddswitch-v0.2.1-linux-x86_64.tar.gz) | 45.12 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.2.1/ddswitch-v0.2.1-linux-x86_64.tar.gz.sha256) |
| Windows x86-64 | [Portable ZIP](https://github.com/Technocyde/ddswitch/releases/download/v0.2.1/ddswitch-v0.2.1-windows-x86_64.zip) | 32.74 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.2.1/ddswitch-v0.2.1-windows-x86_64.zip.sha256) |

The packages include Python and the required codecs. On Linux, make the AppImage executable and open it. If FUSE is unavailable, use `--appimage-extract-and-run` or extract the TAR.GZ and run `ddswitch/ddswitch`. On Windows, extract the ZIP and run `DDSwitch/DDSwitch.exe`. Keep the extracted files together. [Usage and installation](https://github.com/Technocyde/ddswitch/blob/v0.2.1/README.md)

## Game compatibility

The [game compatibility section](https://github.com/Technocyde/ddswitch/blob/v0.2.1/README.md#game-compatibility) records the 19 Bethesda test cases verified on Linux for v0.2.0. The Switch workflow was previously verified through a full playthrough with representative replacements. These in-game tests were not repeated for this interface update.

## Platform testing and limitations

- **Linux** — Both packages require glibc 2.34 or newer based on the symbols used. Testing covered KDE Plasma on one Linux distribution. AppImage extract-and-run startup passed on native Wayland, and the TAR.GZ executable started under XWayland. FUSE mounting was untested.
- **Windows** — The ZIP executable is unsigned. Startup and conversion passed under Wine. Native Windows runtime remains unverified.
- **Automated tests** — All 40 DDS formats passed round trips using each packaged runtime. Representative BNTX conversions and GUI overwrite checks also passed.
- **Texture scope** — DDS and BNTX support single 2D textures. BNTX requires a supported Orin layout, and some BNTX.ZS files require a matching Zstandard dictionary. PNG extraction exports the base mip. Legacy FourCCs carry no colour-space flag. Premultiplied DXT2/DXT4 and premultiplied DX10 BC2/BC3 are unsupported.

## Third-party notices and source

DDSwitch is MIT-licensed. All packages include dependency versions, license texts and attribution in `_internal/licenses/`. The AppImage also includes runtime source links and relinking instructions. [DDSwitch license](https://github.com/Technocyde/ddswitch/blob/v0.2.1/LICENSE) · [Runtime notices](https://github.com/Technocyde/ddswitch/blob/v0.2.1/licenses/runtime-notices.txt) · [Corresponding source and LGPL replacement instructions](https://github.com/Technocyde/ddswitch/blob/v0.2.1/licenses/corresponding-source.md) · [AppImage runtime source](https://github.com/Technocyde/ddswitch/blob/v0.2.1/packaging/appimage-notices/AppImage-source.md)

Qt, PySide6 Essentials and Shiboken6 are used under LGPL-3.0 and can be replaced with compatible modified builds. [Qt 6.12.1 source](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz) · [Qt for Python 6.12.1 source, including Shiboken6](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz)
