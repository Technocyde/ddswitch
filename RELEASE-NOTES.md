# DDSwitch v0.1.1

DDSwitch converts between PNG and DDS and extracts or replaces textures in supported Nintendo Switch BNTX and BNTX.ZS files.

## What’s new

- Expanded ASTC support to all 14 standard 2D block sizes in UNORM and sRGB.
- Added BC7 UNORM and sRGB with full-range alpha and two-channel BC5 UNORM for DDS and BNTX.
- Fixed extraction and replacement for Orin BNTX textures with taller GPU blocks. Replacement preserves the original layout, mip offsets, channel selectors and container metadata.
- sRGB mipmaps filter RGB in linear light and alpha separately.

## Downloads

| Platform | Package | Size | SHA-256 |
| --- | --- | ---: | --- |
| Linux x86-64 | [AppImage](https://github.com/Technocyde/ddswitch/releases/download/v0.1.1/ddswitch-v0.1.1-linux-x86_64.AppImage) | 41.97 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.1.1/ddswitch-v0.1.1-linux-x86_64.AppImage.sha256) |
| Linux x86-64 | [Portable TAR.GZ](https://github.com/Technocyde/ddswitch/releases/download/v0.1.1/ddswitch-v0.1.1-linux-x86_64.tar.gz) | 45.10 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.1.1/ddswitch-v0.1.1-linux-x86_64.tar.gz.sha256) |
| Windows x86-64 | [Portable ZIP](https://github.com/Technocyde/ddswitch/releases/download/v0.1.1/ddswitch-v0.1.1-windows-x86_64.zip) | 32.72 MiB | [Checksum](https://github.com/Technocyde/ddswitch/releases/download/v0.1.1/ddswitch-v0.1.1-windows-x86_64.zip.sha256) |

The packages include Python and the required codecs. On Linux, make the AppImage executable and open it. If FUSE is unavailable, use `--appimage-extract-and-run` or extract the TAR.GZ and run `ddswitch/ddswitch`. On Windows, extract the ZIP and run `DDSwitch/DDSwitch.exe`. Keep the extracted files together. [Usage and detailed installation instructions](https://github.com/Technocyde/ddswitch/blob/v0.1.1/README.md)

## Compatibility and limitations

- **Linux:** The measured glibc minimum is 2.34. Native Wayland AppImage startup was tested in extract-and-run mode, and TAR.GZ startup was tested under XWayland. FUSE mounting was untested for this release. X11 and XWayland require the system XCB cursor library.
- **Windows:** The executable is unsigned. Startup and conversion passed under Wine. Native Windows remains unverified.
- **Texture formats:** All 34 supported DDS formats passed packaged round-trip tests. Representative ASTC and BC replacements passed in-game testing. DDS support is limited to single 2D textures, and BNTX requires a supported single 2D Orin layout. PNG extraction exports the base mip. Some BNTX.ZS files require a matching Zstandard dictionary supplied by the user.

## Third-party notices and source

DDSwitch is MIT-licensed. Each archive contains third-party license texts, attribution and version information under `_internal/licenses/`. Qt, PySide6 Essentials and Shiboken6 are used under LGPL-3.0 and can be replaced with compatible modified builds. The AppImage also includes its runtime notices and relinking instructions. [DDSwitch license](https://github.com/Technocyde/ddswitch/blob/v0.1.1/LICENSE) · [Runtime notices](https://github.com/Technocyde/ddswitch/blob/v0.1.1/licenses/runtime-notices.txt) · [Corresponding sources and LGPL replacement instructions](https://github.com/Technocyde/ddswitch/blob/v0.1.1/licenses/corresponding-source.md) · [AppImage runtime sources](https://github.com/Technocyde/ddswitch/blob/v0.1.1/packaging/appimage-notices/AppImage-source.md)

- LGPL source archives: [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz) · [Qt for Python 6.12.1, including Shiboken6](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz)
- Codec sources: [Arm astc-encoder 5.7.1](https://github.com/ARM-software/astc-encoder/archive/refs/tags/5.7.1.tar.gz) · [Pillow 13.0.0](https://files.pythonhosted.org/packages/source/p/pillow/pillow-13.0.0.tar.gz) · [ispc-texcomp 1.0.1](https://files.pythonhosted.org/packages/f5/95/7bcdf50c697780093e6fe08e32fb43c48ab9a96fd6065f2ea33efcb13f9c/ispc_texcomp-1.0.1.tar.gz) · [Pinned ISPC Texture Compressor source](https://github.com/GameTechDev/ISPCTextureCompressor/tree/cd0ef2cf78a80db293d7609100f027960f9e7205) · [python-zstandard 0.26.0](https://files.pythonhosted.org/packages/source/z/zstandard/zstandard-0.26.0.tar.gz)
