#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

build=build/release
mkdir -p "$build/notices"
python3 -m venv "$build/venv-shared"
python="$build/venv-shared/bin/python"
"$python" -m pip install -r packaging/requirements-build.txt
if [ ! -d "$build/astc-source/.git" ]; then
    git clone --depth 1 --branch 5.7.1 https://github.com/ARM-software/astc-encoder.git "$build/astc-source"
fi
cmake -S "$build/astc-source" -B "$build/astcenc" -DCMAKE_BUILD_TYPE=Release \
    -DASTCENC_ISA_NONE=ON -DCMAKE_EXE_LINKER_FLAGS=""
cmake --build "$build/astcenc" --parallel 4
cp "$build/astc-source/LICENSE.txt" "$build/notices/astc-encoder-5.7.1.txt"
cp "$build/astc-source"/Source/ThirdParty/* "$build/notices/"
"$python" - <<'PY'
import sys
from pathlib import Path
from importlib.metadata import version

directory = Path("build/release/notices")
license_file = Path(sys.base_prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt"
(directory / "CPython-LICENSE.txt").write_bytes(license_file.read_bytes())
packages = ("PySide6-Essentials", "shiboken6", "Pillow", "ispc-texcomp", "zstandard", "PyInstaller")
(directory / "versions.txt").write_text(
    f"CPython {sys.version.split()[0]}\nastc-encoder 5.7.1\n"
    + "".join(f"{package} {version(package)}\n" for package in packages),
    encoding="utf-8",
)
PY
"$python" -m PyInstaller --noconfirm --clean --workpath "$build/pyinstaller" packaging/ddswitch.spec
cp packaging/install-user.sh packaging/ddswitch.desktop dist/ddswitch/
version=$("$python" -c 'from ddswitch import __version__; print(__version__)')
artifact="ddswitch-v$version-linux-x86_64.tar.gz"
tar -C dist -czf "dist/$artifact" ddswitch
(cd dist && sha256sum "$artifact" > "$artifact.sha256")
