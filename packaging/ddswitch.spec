# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import platform
from importlib import metadata
from PyInstaller.utils.hooks import copy_metadata

root = Path(SPECPATH).parent
encoder = root / "build" / "release" / "astcenc" / "Source" / "astcenc-none"
if platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64"):
    raise SystemExit("This build targets Linux x86-64.")
if not encoder.is_file():
    raise SystemExit("Run packaging/build-linux.sh to build the release encoder.")

notices = []
for package in ("Pillow", "zstandard", "PySide6-Essentials", "shiboken6", "PyInstaller"):
    notices += copy_metadata(package)
    distribution = metadata.distribution(package)
    for file in distribution.files or ():
        if "license" in str(file).lower() and Path(distribution.locate_file(file)).is_file():
            notices.append((str(distribution.locate_file(file)), "licenses/" + package))

a = Analysis(
    [str(root / "packaging" / "entry.py")],
    pathex=[str(root)],
    binaries=[(str(encoder), "ddswitch/bin")],
    datas=notices + [
        (str(root / "ddswitch" / "assets"), "ddswitch/assets"),
        (str(root / "LICENSE"), "licenses"),
        (str(root / "licenses"), "licenses"),
        (str(root / "build" / "release" / "notices"), "licenses"),
    ],
    hiddenimports=["ddswitch.bntx"],
    excludes=[
        "numpy", "scipy", "tkinter",
        # DDSwitch reads and writes PNG. Pillow's core still loads its linked
        # JPEG, TIFF and JPEG 2000 libraries.
        "PIL._avif", "PIL._webp", "PIL._imagingcms", "PIL._imagingft",
        "zstandard._cffi",
    ],
)
# The wheel supplies Qt. The desktop's graphics and input libraries come
# from the target system, rather than being copied from the build host.
a.exclude_system_libraries()
desktop_platforms = {"libqwayland.so", "libqxcb.so", "libqoffscreen.so"}
a.binaries = [
    item for item in a.binaries
    if ("/plugins/imageformats/" not in item[0] or item[0].endswith("/libqsvg.so"))
    and ("/plugins/platforms/" not in item[0] or Path(item[0]).name in desktop_platforms)
    and not any(f"/plugins/{group}/" in item[0] for group in
                ("egldeviceintegrations", "generic", "networkinformation", "tls"))
]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ddswitch",
          console=False, strip=True)
coll = COLLECT(exe, a.binaries, a.datas, name="ddswitch", strip=True)
