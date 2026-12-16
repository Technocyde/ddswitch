# DDSwitch

DDSwitch is a drag-and-drop texture converter for PNG, ASTC DDS and supported
Nintendo Switch BNTX textures.

| Conversion | Support |
| --- | --- |
| PNG ↔ DDS | 2D ASTC 5×5 UNORM and sRGB. PNG to DDS supports optional mipmaps and RGBA channel mapping. |
| BNTX / BNTX.ZS → PNG | Extracts the base mip and applies the original channel selectors. |
| PNG → BNTX / BNTX.ZS | Uses an original texture with matching dimensions to preserve mipmaps, channel selectors and container layout. |

Choose a conversion mode and drop the input files onto the window. For BNTX
replacement, select the original texture first. If a compressed texture
requires a Zstandard dictionary, select the directory under **File → Settings**.
DDSwitch locates the dictionary by ID. It saves numbered copies when output
names already exist.

BNTX support is limited to single 2D ASTC 5×5 Orin textures with block height 1.
Replacement requires distinct nonconstant channel selectors. ASTC compression
is lossy and uses 8-bit samples.

## Linux downloads

Extract `ddswitch-v0.1.0-linux-x86_64.tar.gz` and run `./ddswitch/ddswitch`.
Keep the extracted files together. The Linux x86-64 bundle has a measured minimum glibc
requirement of 2.34, based on its ELF symbol versions. Startup was verified on
KDE Plasma Wayland and XWayland on the test system. Other distributions were
untested. System graphics libraries are required. X11 and XWayland also
require the XCB cursor library, named `libxcb-cursor0` on Debian and Ubuntu.

Run `./ddswitch/install-user.sh` to register or update the application menu
entry and SVG icon. Native Wayland desktops use the registered entry to
associate the window with its icon. The installer requires no administrator
privileges. Keep the bundle at the registered location.

For the AppImage, mark it executable and run it. Use
`--appimage-extract-and-run` if FUSE is unavailable.

```sh
chmod +x ddswitch-v0.1.0-linux-x86_64.AppImage
./ddswitch-v0.1.0-linux-x86_64.AppImage
```

To register the AppImage in your application menu, run it with
`--install-desktop`. Both Linux downloads use the same application bundle
and glibc baseline.

## Windows download

Extract `ddswitch-v0.1.0-windows-x86_64.zip` and open
`DDSwitch\DDSwitch.exe`. Keep the `_internal` directory alongside the
executable. The portable ZIP includes Python, Qt and the encoder.

## Run from source

Use Python 3.10 or newer. From the repository root, create an environment,
install the requirements and run DDSwitch.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m ddswitch
```

On Windows, use `py -3 -m venv .venv` and replace `.venv/bin/python` with
`.\.venv\Scripts\python.exe`.

Put a compatible CLI from the [Arm astc-encoder releases](https://github.com/ARM-software/astc-encoder/releases)
on your PATH, or build it from source with Git, CMake and a C++14 compiler.

```sh
git clone --depth 1 --branch 5.7.1 https://github.com/ARM-software/astc-encoder.git build/astc-encoder
cmake -S build/astc-encoder -B build/astcenc -DCMAKE_BUILD_TYPE=Release -DASTCENC_ISA_NONE=ON -DASTCENC_UNIVERSAL_BUILD=OFF
cmake --build build/astcenc --config Release
```

On Linux, `./packaging/install-user.sh --source` registers a source launcher.

## Build the Linux release

Use Podman on Linux x86-64. The build creates a shared CPython 3.12 runtime,
installs pinned wheels in an isolated environment, and compiles the encoder
inside the glibc 2.34 build image.

```sh
podman run --rm --userns=keep-id -v "$PWD:/project" -w /project \
  quay.io/pypa/manylinux_2_34_x86_64@sha256:022042a7dbcc4050204697f37ca473b7196606c57946e32d88b04011afec4e8d \
  packaging/build-manylinux.sh
```

The executable directory and release archive appear in `dist/`. The bundle
contains its component versions, third-party notices and corresponding source
information under `_internal/licenses/`. See [corresponding source](licenses/corresponding-source.md)
for exact downloads and library replacement instructions.

To package that bundle as an AppImage, download the x86-64
[appimagetool](https://github.com/AppImage/appimagetool/releases/tag/continuous)
and [Type 2 runtime](https://github.com/AppImage/type2-runtime/releases/tag/continuous).
Name the files as shown below. The builder checks the runtime hash to match
the source and notices provided with the AppImage.

```sh
chmod +x appimagetool-x86_64.AppImage
./packaging/build-appimage.sh ./appimagetool-x86_64.AppImage ./runtime-x86_64
```

## Build the Windows release

Run this command from the repository root with Windows x86-64 Python 3.12.10.
The build creates an isolated environment, installs pinned wheels and verifies
the Windows encoder download. The portable ZIP and checksum appear in `dist/`.

```powershell
py -3.12 packaging/build-windows.py
```

The **Build Windows package** workflow can also be run manually in GitHub
Actions. It uploads the ZIP and checksum as build artifacts.

## Credits

DDSwitch is distributed under the [MIT License](LICENSE). DDS header handling
is adapted from [Blender-DDS-Addon](https://github.com/matyalatte/Blender-DDS-Addon).
ASTC compression uses [Arm astc-encoder](https://github.com/ARM-software/astc-encoder).
Switch texture layouts were checked against
[Switch Toolbox](https://github.com/KillzXGaming/Switch-Toolbox).
See the [runtime notices](licenses/runtime-notices.txt) for third-party license
and source information.
