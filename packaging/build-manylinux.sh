#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

# Run inside the manylinux_2_34_x86_64 build image.
python_version=3.12.16
build="$(pwd)/build/release"
prefix="$build/cpython"
mkdir -p "$build"
/opt/python/cp312-cp312/bin/python -m pip download --only-binary=:all: \
    --dest "$build/wheels" -r packaging/requirements-build.txt
if [ ! -x "$prefix/bin/python3" ]; then
    curl --fail --location "https://www.python.org/ftp/python/$python_version/Python-$python_version.tar.xz" -o "$build/cpython.tar.xz"
    tar -C "$build" -xf "$build/cpython.tar.xz"
    (
        cd "$build/Python-$python_version"
        ./configure --prefix="$prefix" --enable-shared --with-ensurepip=install
        make -j "${BUILD_JOBS:-8}"
        make install
    )
fi
export PATH="$prefix/bin:$PATH"
export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PIP_NO_INDEX=1
export PIP_FIND_LINKS="$build/wheels"
exec packaging/build-linux.sh
