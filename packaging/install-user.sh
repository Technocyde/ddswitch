#!/bin/sh
set -eu

project=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
source_path=
if [ "${1:-}" = "--source" ]; then
    source_path=$project
    executable="$project/.venv/bin/python"
    if [ ! -x "$executable" ]; then
        executable=$(command -v python3)
    fi
    artwork="$project/ddswitch/assets/icon.svg"
else
    bundle=${1:-"$project/dist/ddswitch"}
    if [ ! -x "$bundle/ddswitch" ]; then
        echo "Bundle not found: $bundle/ddswitch" >&2
        exit 1
    fi
    bundle=$(cd "$bundle" && pwd)
    executable="$bundle/ddswitch"
    artwork="$bundle/_internal/ddswitch/assets/icon.svg"
fi
data_dir=${XDG_DATA_HOME:-"$HOME/.local/share"}
apps_dir="$data_dir/applications"
icons_dir="$data_dir/icons/hicolor/scalable/apps"
mkdir -p "$apps_dir"
desktop="$apps_dir/ddswitch.desktop"
staged_desktop=$(mktemp "$apps_dir/.ddswitch.XXXXXX")
trap 'rm -f "$staged_desktop"' EXIT
mkdir -p "$icons_dir"
cp "$artwork" "$icons_dir/ddswitch.svg"
# Desktop Exec arguments use double quotes and backslash escaping.
escaped=$(printf '%s' "$executable" | sed 's/[\\"\`$]/\\\\&/g; s/%/%%/g')
launcher=$(dirname "$0")/ddswitch.desktop
while IFS= read -r line; do
    case "$line" in
        Exec=*)
            if [ -n "$source_path" ]; then
                printf 'Exec="%s" -m ddswitch\n' "$escaped"
                printf 'Path=%s\n' "$(printf '%s' "$source_path" | sed 's/\\/\\\\/g')"
            else
                printf 'Exec="%s"\n' "$escaped"
            fi
            ;;
        *) printf '%s\n' "$line" ;;
    esac
done < "$launcher" > "$staged_desktop"
chmod 644 "$staged_desktop"
mv -fT "$staged_desktop" "$desktop"
echo "Installed launcher: $desktop"
