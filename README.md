<p align="center">
  <img src="ddswitch/assets/icon.svg" alt="DDSwitch logo" width="128">
</p>

<h1 align="center">DDSwitch</h1>

<p align="center">
  <strong>Drop. Convert. Done.</strong>
</p>

<p align="center">
  <img src="docs/screenshot-dds.png" alt="DDS conversion" width="48%">
  <img src="docs/screenshot-bntx.png" alt="BNTX conversion" width="48%">
</p>

DDSwitch is a free, open-source texture conversion utility for Linux and Windows, designed to simplify texture conversion for game modding and development.

Its lightweight, drag-and-drop interface eliminates the need for command-line texture converters or dedicated image editing plugins.

## Features

- PNG to DDS and DDS to PNG conversion.
- All 14 standard 2D ASTC block sizes, BC1/BC2/BC3/BC7 in UNORM and sRGB, BC4/BC5 UNORM, and legacy uncompressed RGB and RGBA DDS.
- Optional mipmap generation.
- Custom RGBA channel mapping.
- Nintendo Switch BNTX texture extraction and replacement.
- Zstandard compression and dictionary support.
- Native Linux desktop integration.
- Portable distributions with no mandatory installation.

## Downloads

Download the latest version from the GitHub Releases page.

| Platform | Package |
| --- | --- |
| Linux x86-64 | AppImage (recommended) |
| Linux x86-64 | Portable TAR.GZ |
| Windows x86-64 | Portable ZIP |

All packages include the required runtime dependencies and ASTC encoder. A separate Python installation is not required.

### Linux — AppImage

Download the AppImage, enable executable permissions through your file manager and double-click to launch.

Alternatively, from a terminal, substituting the filename you downloaded:

```sh
chmod +x ddswitch-v0.2.0-linux-x86_64.AppImage
./ddswitch-v0.2.0-linux-x86_64.AppImage
```

To optionally register DDSwitch in your application menu:

```sh
./ddswitch-v0.2.0-linux-x86_64.AppImage --install-desktop
```

If FUSE is unavailable, launch the AppImage with `--appimage-extract-and-run`.

### Linux — Portable archive

Extract the TAR.GZ archive and launch the `ddswitch` executable inside the extracted folder.

An optional `install-user.sh` script is included for application menu integration without administrator privileges.

Keep the extracted files together.

### Windows — Portable ZIP

Extract the ZIP archive and launch `DDSwitch.exe` inside the extracted DDSwitch folder.

Keep the accompanying `_internal` directory alongside the executable. No installer or administrator privileges are required for normal use.

## Usage

1. Select a conversion mode.
2. Configure any applicable conversion options.
3. Drop your texture files onto the application window.

When an output already exists, choose **Replace**, **Rename** or **Cancel**. Rename opens **Save As** and keeps the output extension. Cancellation or a failed conversion leaves existing files intact.

### Supported conversions

| Conversion | Details |
| --- | --- |
| PNG → DDS | ASTC 2D, BC1–BC3 and BC7 in UNORM or sRGB, BC4/BC5 UNORM, and uncompressed RGB 8:8:8 or RGBA 8:8:8:8. Optional mipmaps and channel mapping. |
| DDS → PNG | Extracts the base mip of supported DDS textures. BC4 exports as grayscale. BC5 exports red and green data in an RGB PNG with blue set to zero. |
| BNTX / BNTX.ZS → PNG | Extracts the base mip of supported ASTC, BC1, BC3, BC4, BC5 or BC7 Orin textures and applies the original channel selectors. |
| PNG → BNTX / BNTX.ZS | Replaces texture data while preserving the original mip chain, channel selectors and container layout. |

### BNTX texture replacement

Select the original BNTX or BNTX.ZS texture before dropping the replacement PNG into DDSwitch.

The replacement PNG must match the original dimensions. DDSwitch proposes the original texture filename in the PNG folder. If the original texture is there, you can replace it in place after confirming.

For BC4 material textures with repeated red selectors, edit the grayscale values in an opaque PNG, or retain the matching channels in the extracted RGBA PNG. DDSwitch keeps the original selectors and rejects conflicting values when several outputs share one stored channel.

For compressed textures requiring a Zstandard dictionary, configure the dictionary directory under **File → Settings**. DDSwitch automatically locates the required dictionary by ID.

## Compatibility and limitations

### Texture formats

- DDS and BNTX support single 2D textures. BNTX requires the supported Orin block-linear layout. DDSwitch uses the block height declared by the texture and adjusts it for small mip levels.
- BC1, BC2 and BC3 UNORM export as legacy DXT1, DXT3 and DXT5. These FourCCs carry no colour-space flag. The sRGB options use DX10 headers to signal sRGB and filter RGB mipmaps in linear light. BC7 also uses DX10. Legacy uncompressed RGB and RGBA use pixel masks. [Microsoft DDS guide](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dx-graphics-dds-pguide)
- BC4 accepts BC4U, ATI1 and DX10. BC5 accepts BC5U, ATI2, 3DC2 and DX10. Premultiplied DXT2/DXT4 and premultiplied DX10 BC2/BC3 are unsupported.
- Block compression is lossy. BC1 alpha is binary, BC2 uses explicit four-bit alpha, and BC3 uses interpolated alpha. BC2 and BC3 mipmaps filter alpha separately. BC4 DDS stores mapped red. BC5 DDS stores mapped red and green, without blue or alpha. BC7 and ASTC retain full-range alpha. sRGB mipmaps filter RGB in linear light and alpha separately.

The Switch workflow was verified through a full playthrough with representative texture replacements. BC3 extraction and replacement were also checked on supported Orin BNTX textures in conversion tests.

### Bethesda compatibility on Linux

All 19 primary cases passed in manual in-game testing, including the native full mip chains. These results cover the listed formats and texture slots.

| Game | Verified cases |
| --- | --- |
| Morrowind and OpenMW, tested separately | DXT1 diffuse and cutout alpha, DXT5 graded alpha |
| Oblivion (2006) | DXT1 diffuse, DXT3/DXT5/uncompressed RGBA normal and gloss. The tested MO2 setup required SkyBSA archive invalidation. |
| Fallout 3 and New Vegas, tested separately | DXT1 diffuse and DXT5 normal/gloss on world models under interior and exterior lighting |
| Skyrim Legendary Edition | DXT1 diffuse and DXT5 normal/gloss |
| Skyrim Special Edition | DXT1 diffuse, DXT5 normal/gloss and BC7 sRGB diffuse |

### Bethesda DDS export

Match the original texture’s dimensions, mip count and channel meanings. For older loaders, start with legacy DXT1 for opaque or cutout textures, and legacy DXT5 for smooth alpha or normal maps with a specular channel. Use DXT3 when matching an existing DXT3 texture. The legacy header leaves colour interpretation to the game. Use the explicit sRGB option only when the target accepts DX10 headers.

Skyrim Special Edition can use BC7 for colour with alpha. For a Skyrim Legendary Edition workflow, start with DXT1 or DXT5. Legacy uncompressed RGBA is available where the target expects it or compression would damage important detail. [Skyrim format guide](https://wiki.beyondskyrim.org/wiki/Arcane_University:DDS_Data_Format) · [Oblivion texture guide](https://cs.uesp.net/wiki/DDS) · [Fallout 3 and New Vegas texture guide](https://geckwiki.com/index.php?title=DDS)

### Linux

The Linux packages have a measured minimum glibc symbol requirement of 2.34.

DDSwitch has been successfully tested on KDE Plasma Wayland and XWayland, including AppImage extract-and-run startup and packaged texture conversion. Other Linux distributions remain untested.

System graphics libraries are required. X11 and XWayland also require the XCB cursor library (`libxcb-cursor0` on Debian and Ubuntu).

### Windows

The unsigned Windows x86-64 package has been successfully tested under Wine, including DDS and BNTX conversion. Native Windows compatibility has not yet been verified.

## Building from source

### Requirements

- Python 3.11 or newer
- PySide6 Essentials
- Pillow
- ispc-texcomp
- Zstandard
- Arm ASTC Encoder

Clone the repository and run the following commands from its root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m ddswitch
```

On Windows, create the environment using `py -3 -m venv .venv` and replace `.venv/bin/python` with `.\.venv\Scripts\python.exe`.

### ASTC encoder

Place a compatible executable from the [Arm ASTC Encoder releases](https://github.com/ARM-software/astc-encoder/releases) on your PATH, or build it from source using Git, CMake and a C++14 compiler:

```sh
git clone --depth 1 --branch 5.7.1 https://github.com/ARM-software/astc-encoder.git build/astc-encoder
cmake -S build/astc-encoder -B build/astcenc -DCMAKE_BUILD_TYPE=Release -DASTCENC_ISA_NONE=ON -DASTCENC_UNIVERSAL_BUILD=OFF
cmake --build build/astcenc --config Release
```

DDSwitch automatically discovers compatible encoder executables in the expected build directory.

On Linux, an optional source launcher can be registered using:

```sh
./packaging/install-user.sh --source
```

## Release packaging

### Linux

The Linux release is built using Podman, an isolated CPython 3.12 environment, pinned dependencies and a glibc 2.34 build image.

From the repository root:

```sh
podman run --rm --userns=keep-id -v "$PWD:/project" -w /project \
  quay.io/pypa/manylinux_2_34_x86_64@sha256:022042a7dbcc4050204697f37ca473b7196606c57946e32d88b04011afec4e8d \
  packaging/build-manylinux.sh
```

The executable bundle and portable release archive are generated in `dist/`.

### AppImage

Download the x86-64 [appimagetool](https://github.com/AppImage/appimagetool/releases/tag/continuous) and [Type 2 runtime](https://github.com/AppImage/type2-runtime/releases/tag/continuous).

The packaging script verifies the runtime checksum against the version documented in the accompanying source and license notices.

```sh
chmod +x appimagetool-x86_64.AppImage
./packaging/build-appimage.sh ./appimagetool-x86_64.AppImage ./runtime-x86_64
```

### Windows

Run the following command from the repository root using Windows x86-64 Python 3.12.10:

```powershell
py -3.12 packaging/build-windows.py
```

The build creates an isolated environment, installs pinned dependencies and verifies the Windows encoder download.

The portable ZIP and SHA-256 checksum are generated in `dist/`.

The **Build Windows package** workflow can also be triggered manually through GitHub Actions.

## Feedback and contributions

Bug reports, feature requests and contributions are welcome through GitHub Issues and Pull Requests.

When reporting a conversion issue, please include your operating system, conversion mode, texture format and any relevant error messages.

## License and credits

DDSwitch is distributed under the [MIT License](LICENSE).

- [Arm ASTC Encoder](https://github.com/ARM-software/astc-encoder) — ASTC compression and decompression.
- [Blender-DDS-Addon](https://github.com/matyalatte/Blender-DDS-Addon) — adapted DDS header handling.
- [Pillow](https://python-pillow.org/) — image processing, BC1–BC5 compression and BC decompression.
- [ISPC Texture Compressor](https://github.com/GameTechDev/ISPCTextureCompressor) and [ispc-texcomp](https://github.com/K0lb3/ispc_texcomp_py) — BC7 compression.
- [Switch Toolbox](https://github.com/KillzXGaming/Switch-Toolbox) — Switch texture layout reference.
- [Qt for Python](https://wiki.qt.io/Qt_for_Python) — application framework.

See the [third-party runtime notices](licenses/runtime-notices.txt) and [corresponding source information](licenses/corresponding-source.md) for dependency licenses, source downloads and LGPL library replacement instructions.
