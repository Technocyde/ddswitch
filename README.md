<p align="center">
  <img src="ddswitch/assets/icon.svg" alt="DDSwitch logo" width="128">
</p>

<h1 align="center">DDSwitch</h1>

<p align="center">
  <strong>Drop. Convert. Done.</strong>
</p>

<p align="center">
  <img src="docs/screenshot-midnight-gold.png" alt="Midnight Gold showing ASTC export, mipmaps and green-to-alpha mapping" width="48%">
  <img src="docs/screenshot-pistachio-latte.png" alt="Pistachio Latte ready to replace a BNTX.ZS texture from a PNG" width="48%">
</p>

DDSwitch is a free, open-source texture converter for Linux and Windows. Convert between PNG and DDS for game mods and development, or extract a Nintendo Switch texture, edit it as a PNG and put it back into the original BNTX file.

## Downloads

**[Download the latest release](https://github.com/Technocyde/ddswitch/releases/latest)**

Choose a standalone package for your system. Each includes Python and the texture encoders. No installer is required.

| Platform | Package | How to start |
| --- | --- | --- |
| Linux x86-64 | **AppImage** (recommended) | In the file’s properties, allow it to run as a program. Double-click to open. |
| Linux x86-64 | Portable TAR.GZ | Extract the archive and open `ddswitch` inside the extracted folder. |
| Windows x86-64 | Portable ZIP | Choose **Extract All**, then open `DDSwitch.exe` in the extracted folder. |

Keep extracted files together, including the `_internal` folder. Linux packages require glibc 2.34 or newer. The Windows executable is unsigned and has been tested under Wine only.

<details>
<summary>Platform requirements, Linux launcher and troubleshooting</summary>

**Linux.** The highest required glibc symbol version is 2.34. Testing covered KDE Plasma Wayland and XWayland on one distribution, including AppImage extract-and-run startup and packaged conversion. System graphics libraries are required. X11 and XWayland also need the XCB cursor library (`libxcb-cursor0` on Debian and Ubuntu).

To launch from a terminal, open the download folder and substitute the filename you downloaded for `DDSwitch.AppImage`.

```sh
chmod +x DDSwitch.AppImage
./DDSwitch.AppImage
```

If FUSE is unavailable, run `./DDSwitch.AppImage --appimage-extract-and-run` or use the TAR.GZ package.

For an application menu entry, put the application where you plan to keep it. Run `./DDSwitch.AppImage --install-desktop` or run `./install-user.sh` from the extracted TAR.GZ folder. Neither requires administrator privileges.

**Windows.** The x86-64 ZIP passed startup and DDS and BNTX conversion tests under Wine. Native Windows remains unverified.

</details>

## Features

- Convert a single texture or a batch of files in one operation.
- Export ASTC or BC textures with optional mipmaps and custom RGBA channel mapping.
- Extract and replace supported BNTX and compressed BNTX.ZS textures, including files that require a Zstandard dictionary.
- Follow the desktop’s dark or light appearance with Midnight Gold and Pistachio Latte.

## Quick start

1. Choose a **Conversion mode**.
2. For **PNG → DDS**, choose a format and any options you need. For **PNG → BNTX**, use **Browse…** to select the original texture. The PNG must match its dimensions.
3. Drop one or more files anywhere on the window or click the drop area to browse. You can also use **File → Open** (**Ctrl+O**) or press **Enter** or **Space** when the drop area has focus.

Conversion starts immediately. DDSwitch saves each result beside its input. BNTX replacements use the original texture’s filename in the PNG folder.

If a file already exists, choose **Replace**, **Rename** or **Cancel**. Rename opens **Save As** and keeps the file extension. Existing files stay intact on cancellation or failure. Check the status line for results and **Details…** for individual errors.

## Supported formats

DDSwitch works with single 2D textures. Arrays and cubemaps are unsupported.

| Conversion | Supported textures |
| --- | --- |
| PNG → DDS | All 14 standard 2D ASTC block sizes and BC1, BC2, BC3 and BC7 in UNORM or sRGB. BC4 and BC5 in UNORM. Uncompressed RGB 8:8:8 and RGBA 8:8:8:8. |
| DDS → PNG | The same families. Exports the largest mip level. |
| BNTX / BNTX.ZS → PNG | ASTC, BC1, BC3, BC4, BC5 and BC7 in the supported Orin layout. Exports the largest mip with the original channel selectors applied. |
| PNG → BNTX / BNTX.ZS | Uses the original texture’s format, mip count, channel selectors and layout. |

<details>
<summary>Choosing a DDS format, colour encoding and mipmaps</summary>

Start with the original texture’s format. **UNORM** is common for normal maps and masks. **sRGB** is common for colour textures such as diffuse and albedo maps. Check which headers the game accepts before choosing sRGB.

- **BC1, BC2 and BC3** in UNORM use legacy DXT1, DXT3 and DXT5 FourCCs with no colour-space flag. Their sRGB variants use DX10 headers. BC7 also uses DX10. Uncompressed RGB and RGBA use legacy pixel masks. [Microsoft DDS guide](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dx-graphics-dds-pguide)
- **Alpha** can represent transparency or material data such as gloss. BC1 alpha is binary, BC2 uses four bits per pixel and BC3 interpolates alpha. BC7 and ASTC retain full-range alpha. Block compression is lossy. Smaller ASTC blocks generally preserve more detail and produce larger files.
- **Generate mipmaps** creates smaller copies for viewing at a distance. DDSwitch filters sRGB colour in linear light and alpha separately. BC2 and BC3 also filter alpha separately in UNORM.
- **Channel mapping** assigns a source channel, zero or one to each RGBA output. For example, set A to G to copy green into alpha. **Reset** restores RGBA order. BC4 stores mapped red and extracts as grayscale. BC5 stores mapped red and green and extracts as RGB with blue set to zero.
- **DDS import** accepts BC4U, ATI1 and DX10 for BC4, and BC5U, ATI2, 3DC2 and DX10 for BC5. Premultiplied DXT2/DXT4 and premultiplied DX10 BC2/BC3 are unsupported.

</details>

<details>
<summary>BNTX replacement, grayscale textures and Zstandard dictionaries</summary>

If you click the drop area before choosing the original, DDSwitch asks for it first. Choose the replacement PNG next. You can replace the original in place after confirmation if it’s in the PNG folder. Keep a backup if you need the original later.

When replacing multiple PNGs from the same folder using one template, choose Rename to keep each result under a separate filename.

DDSwitch preserves the original mip offsets and alignment. It uses the declared Orin block height and reduces it for smaller mips. For BC4 textures with repeated red selectors, edit an opaque grayscale PNG or keep the corresponding channels identical in the extracted RGBA PNG. DDSwitch rejects conflicting values for a shared channel.

If a BNTX.ZS file requires a dictionary, select the folder containing your dictionaries under **File → Settings**. DDSwitch finds the required dictionary by ID. Other files need no dictionary setup.

</details>

## Game compatibility

<details>
<summary>Verified Bethesda and Switch workflows, test results and export guidance</summary>

These in-game checks predate v0.2.1. They were not repeated for this interface update.

### Bethesda compatibility on Linux

All 19 primary cases passed in v0.2.0 manual in-game testing, including the native full mip chains. These results cover the listed formats and texture slots.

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

### Nintendo Switch

The Switch workflow was verified through a full playthrough with representative texture replacements. BC3 extraction and replacement were also checked on supported Orin BNTX textures in conversion tests.

</details>

## Building from source

<details>
<summary>Source setup and packaging for Linux and Windows</summary>

### Requirements

- Python 3.11 or newer
- PySide6 Essentials
- Pillow
- ispc-texcomp
- Zstandard
- Arm ASTC Encoder

Clone the repository, then run these commands from its root.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m ddswitch
```

On Windows, create the environment using `py -3 -m venv .venv` and replace `.venv/bin/python` with `.\.venv\Scripts\python.exe`.

### ASTC encoder

Place a compatible executable from the [Arm ASTC Encoder releases](https://github.com/ARM-software/astc-encoder/releases) on your PATH, or build it from source using Git, CMake and a C++14 compiler.

```sh
git clone --depth 1 --branch 5.7.1 https://github.com/ARM-software/astc-encoder.git build/astc-encoder
cmake -S build/astc-encoder -B build/astcenc -DCMAKE_BUILD_TYPE=Release -DASTCENC_ISA_NONE=ON -DASTCENC_UNIVERSAL_BUILD=OFF
cmake --build build/astcenc --config Release
```

DDSwitch automatically discovers compatible encoder executables in the expected build directory.

On Linux, run this command to register an optional source launcher.

```sh
./packaging/install-user.sh --source
```

### Linux release packaging

The Linux release is built using Podman, an isolated CPython 3.12 environment, pinned dependencies and a glibc 2.34 build image.

Run the build from the repository root.

```sh
podman run --rm --userns=keep-id -v "$PWD:/project" -w /project \
  quay.io/pypa/manylinux_2_34_x86_64@sha256:022042a7dbcc4050204697f37ca473b7196606c57946e32d88b04011afec4e8d \
  packaging/build-manylinux.sh
```

The executable bundle and portable release archive are generated in `dist/`.

### AppImage packaging

Download the x86-64 [appimagetool](https://github.com/AppImage/appimagetool/releases/tag/continuous) and [Type 2 runtime](https://github.com/AppImage/type2-runtime/releases/tag/continuous).

The packaging script verifies the runtime checksum against the version documented in the accompanying source and license notices.

```sh
chmod +x appimagetool-x86_64.AppImage
./packaging/build-appimage.sh ./appimagetool-x86_64.AppImage ./runtime-x86_64
```

### Windows packaging

Run the following command from the repository root using Windows x86-64 Python 3.12.10.

```powershell
py -3.12 packaging/build-windows.py
```

The build creates an isolated environment, installs pinned dependencies and verifies the Windows encoder download.

The portable ZIP and SHA-256 checksum are generated in `dist/`.

The **Build Windows package** workflow can also be triggered manually through GitHub Actions.

</details>

## Feedback and contributions

[Report a problem or request a feature](https://github.com/Technocyde/ddswitch/issues). For conversion issues, include your operating system, conversion mode, texture format and error message. Pull requests are welcome.

## License and credits

DDSwitch is distributed under the [MIT License](LICENSE).

- [Arm ASTC Encoder](https://github.com/ARM-software/astc-encoder) — ASTC compression and decompression.
- [Blender-DDS-Addon](https://github.com/matyalatte/Blender-DDS-Addon) — adapted DDS header handling.
- [Pillow](https://python-pillow.org/) — image processing, BC1–BC5 compression and BC decompression.
- [ISPC Texture Compressor](https://github.com/GameTechDev/ISPCTextureCompressor) and [ispc-texcomp](https://github.com/K0lb3/ispc_texcomp_py) — BC7 compression.
- [Switch Toolbox](https://github.com/KillzXGaming/Switch-Toolbox) — Switch texture layout reference.
- [Qt for Python](https://wiki.qt.io/Qt_for_Python) — application framework.

See the [third-party runtime notices](licenses/runtime-notices.txt) and [corresponding source information](licenses/corresponding-source.md) for dependency licenses, source downloads and LGPL library replacement instructions.
