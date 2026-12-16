#!/bin/sh
set -eu

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; then
    echo "Usage: $0 APPIMAGETOOL RUNTIME [LINUX_BUNDLE]" >&2
    exit 2
fi
tool=$(realpath "$1")
runtime=$(realpath "$2")
project=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
bundle=$(realpath "${3:-"$project/dist/ddswitch"}")
cd "$project"

printf '%s  %s\n' 617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46 "$runtime" | sha256sum -c -
test -x "$bundle/ddswitch"
test -x "$tool"

mkdir -p build dist
stage=$(mktemp -d "$PWD/build/appimage.XXXXXX")
trap 'rm -rf "$stage"' EXIT
appdir="$stage/DDSwitch.AppDir"
mkdir "$appdir"
cp -a "$bundle/." "$appdir/"
cp packaging/install-user.sh "$appdir/install-user.sh"
cp packaging/ddswitch.desktop "$appdir/ddswitch.desktop"
cp licenses/runtime-notices.txt licenses/corresponding-source.md "$appdir/_internal/licenses/"
ln -s _internal/ddswitch/assets/icon.svg "$appdir/ddswitch.svg"
ln -s ddswitch.svg "$appdir/.DirIcon"
cp packaging/appimage-notices/* "$appdir/_internal/licenses/"
cat > "$appdir/AppRun" <<'APP_RUN'
#!/bin/sh
appdir=$(dirname "$(readlink -f "$0")")
if [ "${1:-}" = "--install-desktop" ]; then
    exec "$appdir/install-user.sh" --appimage "${APPIMAGE:?Run the AppImage file to install its launcher}"
fi
exec "$appdir/ddswitch" "$@"
APP_RUN
chmod +x "$appdir/AppRun"

version=$(python3 -c 'from ddswitch import __version__; print(__version__)')
artifact="ddswitch-v$version-linux-x86_64.AppImage"
export ARCH=x86_64
"$tool" --appimage-extract-and-run --runtime-file "$runtime" "$appdir" "$stage/$artifact"
mv "$stage/$artifact" "dist/$artifact"
(cd dist && sha256sum "$artifact" > "$artifact.sha256")
