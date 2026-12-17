# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import platform
from importlib import metadata
from PyInstaller.utils.hooks import copy_metadata

root = Path(SPECPATH).parent
system = platform.system()
if system not in ("Linux", "Windows") or platform.machine().lower() not in ("x86_64", "amd64"):
    raise SystemExit("This build targets Linux and Windows x86-64.")
windows = system == "Windows"
build = root / "build" / ("windows-release" if windows else "release")
encoder = build / ("astcenc-sse2.exe" if windows else "astcenc/Source/astcenc-none")
name = "DDSwitch" if windows else "ddswitch"
if not encoder.is_file():
    raise SystemExit("Run the build script for this platform first.")

notices = []
for package in ("Pillow", "ispc-texcomp", "zstandard", "PySide6-Essentials", "shiboken6", "PyInstaller"):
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
        (str(build / "notices"), "licenses"),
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
if windows:
    # DDSwitch uses raster Qt Widgets and does not need Mesa software OpenGL.
    a.binaries = [item for item in a.binaries if Path(item[0]).name.lower() != "opengl32sw.dll"]
else:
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
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=name,
          console=False, strip=not windows,
          icon=str(build / "ddswitch.ico") if windows else None)
coll = COLLECT(exe, a.binaries, a.datas, name=name, strip=not windows)
