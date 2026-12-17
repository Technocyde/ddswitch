"""Build a portable Windows x86-64 DDSwitch release."""

import hashlib
from importlib.metadata import version
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
from urllib.request import urlretrieve
import venv
import zipfile

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "windows-release"
DIST = ROOT / "dist"
ASTC_VERSION = "5.7.1"
ASTC_SHA256 = "117ed7cc2b0cc4f3d5774eaa1bde3a2ba75695c2f490e84e4a08d1726c963db8"
ASTC_REPO = "https://github.com/ARM-software/astc-encoder"


def download(url, path, checksum=None):
    if not path.exists():
        partial = path.with_suffix(path.suffix + ".part")
        urlretrieve(url, partial)
        partial.replace(path)
    if checksum and hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise SystemExit(f"Checksum mismatch for {path.name}.")


def generate_icon():
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PIL import Image

    renderer = QSvgRenderer(str(ROOT / "ddswitch" / "assets" / "icon.svg"))
    if not renderer.isValid():
        raise SystemExit("Cannot render the application SVG.")
    icons = []
    for size in (16, 24, 32, 48, 64, 128, 256):
        image = QImage(size, size, QImage.Format.Format_RGBA8888)
        image.fill(0)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        icons.append(Image.frombytes("RGBA", (size, size), image.constBits().tobytes()))
    icons[-1].save(BUILD / "ddswitch.ico", sizes=[icon.size for icon in icons],
                   append_images=icons[:-1])


def build():
    with zipfile.ZipFile(BUILD / "astc-windows.zip") as archive:
        (BUILD / "astcenc-sse2.exe").write_bytes(archive.read("bin/astcenc-sse2.exe"))
    notices = BUILD / "notices"
    notices.mkdir(exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", notices / "CPython-LICENSE.txt")
    with tarfile.open(BUILD / "astc-source.tar.gz") as source:
        for member in source:
            parts = Path(member.name).parts[1:]
            if member.isfile() and (parts == ("LICENSE.txt",) or parts[:2] == ("Source", "ThirdParty")):
                name = f"astc-encoder-{ASTC_VERSION}.txt" if len(parts) == 1 else parts[-1]
                with source.extractfile(member) as contents:
                    (notices / name).write_bytes(contents.read())
    packages = ("PySide6-Essentials", "shiboken6", "Pillow", "ispc-texcomp", "zstandard", "PyInstaller")
    (notices / "versions.txt").write_text(
        f"CPython {platform.python_version()}\nastc-encoder {ASTC_VERSION} (Windows SSE2)\n"
        + "".join(f"{package} {version(package)}\n" for package in packages),
        encoding="utf-8",
    )
    generate_icon()
    windows_dist = BUILD / "dist"
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm",
                    "--distpath", str(windows_dist),
                    "--workpath", str(BUILD / "pyinstaller"), "packaging/ddswitch.spec"],
                   check=True)
    from ddswitch import __version__
    name = f"ddswitch-v{__version__}-windows-x86_64"
    DIST.mkdir(exist_ok=True)
    output = Path(shutil.make_archive(str(DIST / name), "zip", windows_dist, "DDSwitch"))
    with output.open("rb") as archive:
        digest = hashlib.file_digest(archive, "sha256").hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n", encoding="ascii")


def main():
    if sys.platform != "win32" or platform.machine().lower() != "amd64":
        raise SystemExit("Run with 64-bit Windows Python.")
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    BUILD.mkdir(parents=True, exist_ok=True)
    if "--in-venv" in sys.argv:
        build()
        return
    download(f"{ASTC_REPO}/releases/download/{ASTC_VERSION}/astcenc-{ASTC_VERSION}-windows-x64.zip",
             BUILD / "astc-windows.zip", ASTC_SHA256)
    download(f"{ASTC_REPO}/archive/refs/tags/{ASTC_VERSION}.tar.gz", BUILD / "astc-source.tar.gz")
    environment = BUILD / "venv"
    venv.create(environment, with_pip=True)
    interpreter = environment / "Scripts" / "python.exe"
    subprocess.run([interpreter, "-m", "pip", "install", "-r", "packaging/requirements-build.txt"], check=True)
    subprocess.run([interpreter, __file__, "--in-venv"], check=True)


if __name__ == "__main__":
    main()
