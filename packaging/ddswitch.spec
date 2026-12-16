# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import platform
from importlib import metadata
from PyInstaller.utils.hooks import copy_metadata

root = Path(SPECPATH).parent
encoder = root / "build" / "astcenc" / "Source" / "astcenc-none"
if platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64"):
    raise SystemExit("This build targets Linux x86-64.")
if not encoder.is_file():
    raise SystemExit("Build astcenc-none first; see README.md.")

notices = []
for package in ("Pillow", "zstandard", "PySide6", "shiboken6", "PyInstaller"):
    notices += copy_metadata(package)
    distribution = metadata.distribution(package)
    for file in distribution.files or ():
        if "license" in str(file).lower() and Path(distribution.locate_file(file)).is_file():
            notices.append((str(distribution.locate_file(file)), "licenses/" + package))
for directory in ("/usr/share/licenses/qt6-base", "/usr/share/licenses/qt6-svg"):
    if Path(directory).is_dir():
        notices.append((directory, "licenses/" + Path(directory).name))

a = Analysis(
    [str(root / "packaging" / "entry.py")],
    pathex=[str(root)],
    binaries=[(str(encoder), "ddswitch/bin")],
    datas=notices + [
        (str(root / "ddswitch" / "assets"), "ddswitch/assets"),
        (str(root / "LICENSE"), "licenses"),
        (str(root / "licenses"), "licenses"),
    ],
    hiddenimports=["ddswitch.bntx"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ddswitch",
          console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="ddswitch")
