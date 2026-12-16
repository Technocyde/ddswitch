# DDSwitch

DDSwitch converts PNG, 2D ASTC 5×5 DDS and supported BNTX textures using drag and drop.
Choose a direction, then drop one or more matching files onto the window.

For PNG → DDS, choose `ASTC_5X5_UNORM` (the default) or
`ASTC_5X5_UNORM_SRGB` and optionally generate a full mipmap chain. DDS → PNG
uses the base level. Both directions preserve image dimensions. ASTC is lossy
and DDSwitch works with 8-bit LDR samples. DDSwitch preserves the PNG channel
layout through its own DDS files and expands indexed PNGs to RGB or RGBA. Mips
for 16-bit PNGs with a transparency key are generated from the decoded base
level. The sRGB option selects the ASTC profile without applying a gamma
transform to the input samples.

For PNG → DDS, expand **Channel mapping** to select a source for each output
RGBA channel. Choose R, G, B, A, Zero (0), or One (255). Mapping is applied
before mipmaps and compression. A custom mapping produces RGBA output.
**Reset** restores the original channel order.

For **BNTX → PNG**, drop a BNTX or BNTX.ZS file. For **PNG → BNTX**,
choose the original texture to replace and drop a PNG with matching dimensions.
DDSwitch applies its channel selectors and preserves its mipmaps and layout.
If a compressed file requires a Zstandard dictionary, choose its directory
under **File → Settings**. DDSwitch finds the matching dictionary automatically.
The supported BNTX layout is a single 2D ASTC 5×5 texture using Orin
block-linear layout with block height 1. Repeated channel selectors are
supported for extraction. Other layouts and replacement of textures with
repeated channel selectors are rejected.

Outputs are saved beside their sources. If a name is taken, DDSwitch tries
numbered names such as `texture (1).png`.

## Setup

From the root of your DDSwitch clone, use Python 3.10 or newer to create a
virtual environment and install the dependencies.

**Linux and macOS**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

**Windows**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### ASTC encoder

Use an existing ARM `astcenc` installation on your `PATH`, or download a
binary for your platform from the [official releases](https://github.com/ARM-software/astc-encoder/releases)
and put it on your `PATH`. DDSwitch recognizes `astcenc` and variants such as
`astcenc-avx2`, `astcenc-neon`, and `astcenc-none`.

To build from source, run these commands from the DDSwitch clone with Git,
CMake 3.15 or newer, and a C++14 compiler.

```sh
git clone --depth 1 --branch 5.7.1 https://github.com/ARM-software/astc-encoder.git build/astc-encoder
cmake -S build/astc-encoder -B build/astcenc -DCMAKE_BUILD_TYPE=Release -DASTCENC_ISA_NONE=ON -DASTCENC_UNIVERSAL_BUILD=OFF
cmake --build build/astcenc --config Release
```

DDSwitch automatically finds the encoder built this way.

### Launch

On Linux and macOS, run `.venv/bin/python -m ddswitch` from the DDSwitch clone.
On Windows, run the following command from the same directory.

```powershell
.\.venv\Scripts\python.exe -m ddswitch
```

## Third-party notices

DDS header handling is adapted from [Blender-DDS-Addon](https://github.com/matyalatte/Blender-DDS-Addon)
under the [MIT license](licenses/Blender-DDS-Addon.txt). Compression and
decompression use [ARM astc-encoder](https://github.com/ARM-software/astc-encoder),
copyright 2020–2026 Arm Limited,
under the [Apache 2.0 license](licenses/astc-encoder.txt).
Switch texture layout behavior was checked against
[Switch Toolbox](https://github.com/KillzXGaming/Switch-Toolbox), distributed
under the [GNU GPL v3](licenses/Switch-Toolbox.txt).

## Linux executable bundle

For Linux x86-64, build the ASTC encoder as above and install the pinned build
dependencies in the virtual environment. Python 3.14 and CMake are required.

```sh
.venv/bin/python -m pip install -r packaging/requirements-build.txt
.venv/bin/python -m PyInstaller --noconfirm packaging/ddswitch.spec
./dist/ddswitch/ddswitch
```

The `dist/ddswitch` directory is the executable bundle. Keep its contents
together when moving it. The build uses the system's C library and requires a
compatible Linux system. Build on the oldest Linux version you intend to support.

To add the bundle to your application menu without administrator privileges,
run the following command. Keep the bundle at its current location.

```sh
./packaging/install-user.sh
```

The installer writes or updates the desktop launcher and SVG icon in the user
data directory. Run it again after building to switch an existing source
launcher to the bundle.
To remove it, delete `applications/ddswitch.desktop` and `icons/hicolor/scalable/apps/ddswitch.svg` in that directory.

Executable bundles include third-party license texts and notices under
`_internal/licenses`. See [runtime notices](licenses/runtime-notices.txt) for
PySide6, Qt, Pillow, Zstandard and PyInstaller.
