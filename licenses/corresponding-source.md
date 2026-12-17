# DDSwitch corresponding source

DDSwitch is MIT licensed. The Linux bundle contains separately licensed
libraries and tools. See [runtime notices](runtime-notices.txt), the
component versions, license texts, and wheel software bills of materials
included in the bundle.

## Versioned source downloads

| Component | Source download |
| --- | --- |
| Qt 6.12.1, including Qt Base, Wayland and SVG | [Qt 6.12.1 source archive](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz) |
| PySide6 Essentials and Shiboken6 6.12.1 | [Qt for Python 6.12.1 source archive](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz) |
| ICU 73.2 | [ICU4C 73.2 source archive](https://github.com/unicode-org/icu/releases/download/release-73-2/icu4c-73_2-src.tgz) |
| CPython 3.12.16 (Linux) | [CPython 3.12.16 source archive](https://www.python.org/ftp/python/3.12.16/Python-3.12.16.tar.xz) |
| CPython 3.12.10 (Windows) | [CPython 3.12.10 source archive](https://www.python.org/ftp/python/3.12.10/Python-3.12.10.tar.xz) |
| Pillow 13.0.0 | [Pillow 13.0.0 source distribution](https://files.pythonhosted.org/packages/source/p/pillow/pillow-13.0.0.tar.gz) |
| ispc-texcomp 1.0.1 | [PyPI source distribution](https://files.pythonhosted.org/packages/f5/95/7bcdf50c697780093e6fe08e32fb43c48ab9a96fd6065f2ea33efcb13f9c/ispc_texcomp-1.0.1.tar.gz) and [binding source revision](https://github.com/K0lb3/ispc_texcomp_py/tree/f30953391a9b6c619a4dc2a9e3c1cf19ae4bee9f) |
| ISPC Texture Compressor | [Pinned compressor source revision](https://github.com/GameTechDev/ISPCTextureCompressor/tree/cd0ef2cf78a80db293d7609100f027960f9e7205) |
| python-zstandard 0.26.0 | [python-zstandard 0.26.0 source distribution](https://files.pythonhosted.org/packages/source/z/zstandard/zstandard-0.26.0.tar.gz) |
| Arm astc-encoder 5.7.1 | [astc-encoder 5.7.1 source archive](https://github.com/ARM-software/astc-encoder/archive/refs/tags/5.7.1.tar.gz) |
| PyInstaller 6.17.0 | [PyInstaller 6.17.0 source archive](https://github.com/pyinstaller/pyinstaller/archive/refs/tags/v6.17.0.tar.gz) |

The Windows archive uses Arm's official Windows x64 SSE2 executable and the
Windows wheels. It may contain Microsoft Visual C++ runtime DLLs from the
CPython and Qt distributions, which retain their separate redistribution
terms. [Arm 5.7.1 release](https://github.com/ARM-software/astc-encoder/releases/tag/5.7.1) · [Microsoft Visual C++ redistribution](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)

The Windows CPython distribution includes OpenSSL 3.0.16 and libffi 3.4.4.
Its build script identifies the corresponding external sources and Windows
binary build inputs. [CPython 3.12.10 external dependencies](https://github.com/python/cpython/blob/v3.12.10/PCbuild/get_externals.bat) · [CPython OpenSSL source](https://github.com/python/cpython-source-deps/archive/refs/tags/openssl-3.0.16.tar.gz) · [CPython libffi source](https://github.com/python/cpython-source-deps/archive/refs/tags/libffi-3.4.4.tar.gz)

Pillow's bundled native libraries have their notices in its wheel license.
The wheel SBOM identifies their versions and upstream projects. The following
sources correspond to the native Pillow libraries shipped in the Linux bundle.

- [libjpeg-turbo 3.2.0](https://github.com/libjpeg-turbo/libjpeg-turbo/archive/refs/tags/3.2.0.tar.gz)
- [LibTIFF 4.7.2](https://download.osgeo.org/libtiff/tiff-4.7.2.tar.xz)
- [OpenJPEG 2.5.4](https://github.com/uclouvain/openjpeg/archive/refs/tags/v2.5.4.tar.gz)
- [XZ Utils 5.8.4](https://github.com/tukaani-project/xz/archive/refs/tags/v5.8.4.tar.gz)
- [Zstandard 1.5.7](https://github.com/facebook/zstd/archive/refs/tags/v1.5.7.tar.gz)
- [libxcb 1.17.0](https://xorg.freedesktop.org/archive/individual/lib/libxcb-1.17.0.tar.xz)
- [AlmaLinux libXau 1.0.9-3.el8 source RPM](https://vault.almalinux.org/8.10/AppStream/Source/Packages/libXau-1.0.9-3.el8.src.rpm)

## Use modified LGPL libraries

The extracted bundle uses dynamically linked Qt, PySide6 and Shiboken6.
You may modify or replace the LGPL components and run DDSwitch with those
changes. You may reverse engineer DDSwitch to debug changes to the libraries.

1. Extract a separate copy of the DDSwitch archive. Build Qt 6.12.1 as shared
   libraries from the matching source, retaining the SVG, Wayland and XCB
   features you need. Use the Qt for Python 6.12.1 sources to build matching
   bindings and Shiboken against that Qt if you modify them. Follow the
   [Qt Linux build guide](https://doc.qt.io/qt-6.12/linux-building.html)
   and [Qt for Python build guide](https://doc.qt.io/qtforpython-6/building_from_source/index.html).
2. With DDSwitch closed, replace the matching library files under
   `ddswitch/_internal/PySide6/Qt/lib/` and matching plugins under
   `ddswitch/_internal/PySide6/Qt/plugins/`. Keep the installed file names
   and existing symlinks in `ddswitch/_internal/`. For modified bindings,
   replace the corresponding extension modules and shared libraries under
   `ddswitch/_internal/PySide6/` and `ddswitch/_internal/shiboken6/`.
   Use ABI-compatible builds and keep Qt libraries and plugins from the
   same build together.
3. Run `./ddswitch/ddswitch` from the parent directory. If you change an ABI,
   use the DDSwitch source with rebuilt matching PySide6 Essentials and
   Shiboken6 wheels in a virtual environment. The repository README describes
   the source launch and bundle build. To freeze that custom environment,
   substitute the rebuilt wheels for the corresponding entries in
   `packaging/requirements-build.txt` and run the release build.

On Windows, replace the matching DLLs and extension modules in the extracted
ZIP. The Qt DLLs are in `DDSwitch/_internal/PySide6/`. Keep replacements
compatible with the existing names and replace Qt plugins from the same
build. The Windows application starts from `DDSwitch/DDSwitch.exe`.

For an AppImage, extract it with `--appimage-extract`, make replacements
under `squashfs-root/_internal/`, then run `squashfs-root/AppRun`.
See the AppImage's `AppImage-source.md` for its runtime sources and
relinking instructions.

## Redistribute the binary

Keep the license and attribution files in `ddswitch/_internal/licenses/` and
the component metadata and SBOMs. Provide equivalent, no-charge access to
the complete corresponding Qt and Qt for Python source, including any changes
and build or installation material needed for the copies you distribute.
When offering the binary for download, place clear source download directions
beside it and keep source available for recipients. If you use a third-party
source host, verify that it offers equivalent access to the matching source
and that the source remains available. The distributor remains responsible
for that availability. See the [Qt LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations).
