# DDSwitch v0.1.1

- Expanded ASTC support to all 14 standard 2D block sizes in UNORM and sRGB.
- Added BC7 UNORM and sRGB with full-range alpha, and two-channel BC5 UNORM.
- Fixed BNTX extraction and replacement for Orin textures that use taller GPU blocks. The original block height, mip offsets and container metadata are preserved.
- sRGB mip generation filters RGB in linear light and alpha separately.

Representative ASTC and BC texture replacements passed manual in-game testing. BNTX support covers single 2D Orin textures.

The Linux x86-64 AppImage and TAR.GZ and Windows x86-64 portable ZIP include the required codecs. Keep the extracted files together when using an archive. See the README for launch instructions and platform requirements. SHA-256 checksums accompany each download.

# DDSwitch v0.1.0

**Drop. Convert. Done.**

The initial public release of DDSwitch, a free and open-source texture conversion utility for Linux and Windows.

## Highlights

- PNG ↔ DDS conversion for ASTC 5×5 and BC1 in UNORM or sRGB, and BC4 UNORM.
- BNTX and BNTX.ZS extraction and template-based replacement for supported 2D Orin textures, including grayscale BC4 materials.
- Mipmap generation and RGBA channel mapping.
- Replace, Rename or Cancel for existing outputs, including in-place BNTX replacement. Existing files are replaced only after successful conversion.
- Zstandard dictionary support.
- Portable, self-contained packages.

## Downloads

| Platform | Package |
| --- | --- |
| Linux x86-64 | AppImage (recommended) |
| Linux x86-64 | TAR.GZ |
| Windows x86-64 | Portable ZIP |

No mandatory installation or separate Python installation is required. SHA-256 checksums are provided.

See the repository README for usage, installation instructions and supported texture formats.

## Compatibility

BC1 sRGB albedo, BC4 UNORM ambient occlusion and ASTC 5×5 UNORM normal map replacements were verified in-game.

- **Linux:** Successfully tested on KDE Plasma Wayland and XWayland. Measured glibc requirement: 2.34.
- **Windows:** Successfully tested under Wine, including texture conversion. Native Windows compatibility remains unverified.

## Feedback

Bug reports, feature requests and contributions are welcome through GitHub.

## Third-party software

Release packages include third-party license notices, corresponding source information and LGPL library replacement instructions.

Matching LGPL source downloads:

- [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz)
- [Qt for Python 6.12.1](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz)
