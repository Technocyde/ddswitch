# DDSwitch v0.2.0

## What’s new

- Added BC2 (DXT3) and BC3 (DXT5) DDS encoding and decoding in UNORM and sRGB. UNORM writes legacy DXT3/DXT5 headers. Explicit sRGB uses DX10 headers.
- Added legacy uncompressed RGB 8:8:8 and RGBA 8:8:8:8 DDS conversion.
- Added BC3 UNORM and sRGB extraction and replacement for supported Orin BNTX textures.
- Added familiar DXT names to the DDS format dropdown.

## Downloads and compatibility

The v0.2.0 source is under development. Release packages, checksums and platform verification are pending. [DDSwitch releases](https://github.com/Technocyde/ddswitch/releases)

DDS and BNTX support single 2D textures. BNTX requires a supported Orin layout, and some BNTX.ZS files require a matching Zstandard dictionary. PNG extraction exports the base mip. Legacy FourCCs carry no colour-space flag. Premultiplied DXT2/DXT4 and premultiplied DX10 BC2/BC3 are unsupported.

Representative Switch texture replacements passed a full playthrough. Source conversion checks passed for the new formats. Bethesda in-game tests are pending. [Usage and platform guidance](https://github.com/Technocyde/ddswitch/blob/main/README.md)

## Third-party notices and source

DDSwitch is MIT-licensed. DDS header structures are adapted from the MIT-licensed Blender-DDS-Addon. Pillow supplies BC1–BC5 compression and BC decoding. BC7 encoding uses ispc-texcomp and Intel ISPC Texture Compressor. Arm astc-encoder handles ASTC.

See the [runtime notices](https://github.com/Technocyde/ddswitch/blob/main/licenses/runtime-notices.txt) and [corresponding sources and LGPL replacement instructions](https://github.com/Technocyde/ddswitch/blob/main/licenses/corresponding-source.md), including matching Qt, Qt for Python, Pillow and codec sources.
