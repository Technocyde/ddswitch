# DDSwitch v0.2.0

DDSwitch converts PNG and DDS textures and extracts or replaces textures in supported Nintendo Switch BNTX and BNTX.ZS files.

## What’s new

- Added BC2 (DXT3) and BC3 (DXT5) DDS encoding and decoding in UNORM and sRGB, bringing DDS support to 40 formats. UNORM exports use legacy FourCC headers. Explicit sRGB uses DX10.
- Added legacy uncompressed RGB 8:8:8 and RGBA 8:8:8:8 DDS conversion.
- Added BC3 UNORM and sRGB extraction and replacement for supported Orin BNTX textures. Replacement preserves the original layout, mip offsets, and channel selectors.
- Added familiar DXT names to the DDS format dropdown.

## Downloads

| Platform | Package | Size | SHA-256 |
| --- | --- | ---: | --- |
| Linux x86-64 | [AppImage](https://github.com/Technocyde/ddswitch/releases/download/v0.2.0/ddswitch-v0.2.0-linux-x86_64.AppImage) | 41.97 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.2.0/ddswitch-v0.2.0-linux-x86_64.AppImage.sha256) |
| Linux x86-64 | [Portable TAR.GZ](https://github.com/Technocyde/ddswitch/releases/download/v0.2.0/ddswitch-v0.2.0-linux-x86_64.tar.gz) | 45.11 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.2.0/ddswitch-v0.2.0-linux-x86_64.tar.gz.sha256) |
| Windows x86-64 | [Portable ZIP](https://github.com/Technocyde/ddswitch/releases/download/v0.2.0/ddswitch-v0.2.0-windows-x86_64.zip) | 32.73 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.2.0/ddswitch-v0.2.0-windows-x86_64.zip.sha256) |

The packages include Python and the required codecs. On Linux, make the AppImage executable and open it. If FUSE is unavailable, use `--appimage-extract-and-run` or extract the TAR.GZ and run `ddswitch/ddswitch`. On Windows, extract the ZIP and run `DDSwitch/DDSwitch.exe`. Keep the extracted files together. [Usage and installation](https://github.com/Technocyde/ddswitch/blob/v0.2.0/README.md)

## In-game compatibility

All 19 primary Bethesda cases passed manual testing on Linux, including native full mip chains. The results apply to the listed formats and texture slots.

| Game | Verified cases |
| --- | --- |
| Morrowind and OpenMW, tested separately | DXT1 diffuse and cutout alpha, DXT5 graded alpha |
| Oblivion (2006) | DXT1 diffuse, DXT3/DXT5/uncompressed RGBA normal and gloss. The tested MO2 setup required SkyBSA archive invalidation. |
| Fallout 3 and New Vegas, tested separately | DXT1 diffuse and DXT5 normal/gloss on world models under interior and exterior lighting |
| Skyrim Legendary Edition | DXT1 diffuse and DXT5 normal/gloss |
| Skyrim Special Edition | DXT1 diffuse, DXT5 normal/gloss and BC7 sRGB diffuse |

The established Switch workflow was verified through a full playthrough with representative texture replacements. The new BC3 BNTX cases passed automated extraction and replacement checks.

## Platform testing and limitations

- **Linux:** The measured glibc minimum is 2.34. AppImage extract-and-run startup passed on native Wayland, and the TAR.GZ executable started under XWayland. FUSE mounting was untested.
- **Windows:** The ZIP executable is unsigned. Startup and conversion passed under Wine. Native Windows runtime remains unverified.
- **Automated tests:** All 40 DDS formats passed round trips using each packaged runtime. Representative BNTX conversions and GUI overwrite checks also passed.
- **Texture scope:** DDS and BNTX support single 2D textures. BNTX requires a supported Orin layout, and some BNTX.ZS files require a matching Zstandard dictionary. PNG extraction exports the base mip. Legacy FourCCs carry no colour-space flag. Premultiplied DXT2/DXT4 and premultiplied DX10 BC2/BC3 are unsupported.

## Third-party notices and source

DDSwitch is MIT-licensed. All packages include dependency versions, license texts and attribution in `_internal/licenses/`. The AppImage also includes its runtime source and relinking instructions. [DDSwitch license](https://github.com/Technocyde/ddswitch/blob/v0.2.0/LICENSE) · [Runtime notices](https://github.com/Technocyde/ddswitch/blob/v0.2.0/licenses/runtime-notices.txt) · [Corresponding source and LGPL replacement instructions](https://github.com/Technocyde/ddswitch/blob/v0.2.0/licenses/corresponding-source.md) · [AppImage runtime source](https://github.com/Technocyde/ddswitch/blob/v0.2.0/packaging/appimage-notices/AppImage-source.md)

Qt, PySide6 Essentials and Shiboken6 are used under LGPL-3.0 and can be replaced with compatible modified builds. [Qt 6.12.1 source](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz) · [Qt for Python 6.12.1 source, including Shiboken6](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz)
