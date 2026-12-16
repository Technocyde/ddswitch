# AppImage runtime

The Linux AppImage embeds the unmodified AppImage Type 2 runtime at commit
`fedfad51acc2860b2916a1eef32ba4a500ff31ef`. Its MIT notice and its static
library notices accompany this document. The portable TAR.GZ uses no AppImage
runtime.

- [Exact runtime source archive, build scripts and patches](https://github.com/AppImage/type2-runtime/archive/fedfad51acc2860b2916a1eef32ba4a500ff31ef.tar.gz)
- [libfuse 3.15.0 source](https://github.com/libfuse/libfuse/releases/download/fuse-3.15.0/fuse-3.15.0.tar.xz)
- [squashfuse 0.5.2 source](https://github.com/vasi/squashfuse/archive/refs/tags/0.5.2.tar.gz)
- [musl 1.2.5 source](https://musl.libc.org/releases/musl-1.2.5.tar.gz)
- [Zstandard 1.5.6 source](https://github.com/facebook/zstd/archive/refs/tags/v1.5.6.tar.gz)
- [zlib 1.3.2 source](https://github.com/madler/zlib/archive/refs/tags/v1.3.2.tar.gz)
- [mimalloc source and license](https://github.com/microsoft/mimalloc/tree/v2.1.7)
- [Alpine 3.21 package sources and build recipes](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.21-stable)

The runtime build applies its included libfuse patch. To relink the runtime
against modified libfuse, extract the runtime source, replace or modify
libfuse in `scripts/common/install-dependencies.sh`, and follow the runtime's
`BUILD.md` container build instructions. Use appimagetool's `--runtime-file`
option to package the same DDSwitch AppDir with the resulting runtime. An
AppDir can be recovered by running the original AppImage with
`--appimage-extract`. The AppImage can also be launched with
`--appimage-extract-and-run`.

Provide equivalent access to complete corresponding source, including the
runtime build scripts and patches, when distributing the AppImage.
