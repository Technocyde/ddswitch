"""Paths to resources shipped with DDSwitch."""

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
ICON_PATH = PACKAGE_DIR / "assets" / "icon.svg"
LICENSE_PATH = PACKAGE_DIR.parent / "licenses" / "LICENSE"
if not LICENSE_PATH.is_file():
    LICENSE_PATH = PACKAGE_DIR.parent / "LICENSE"
