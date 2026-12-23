"""DDS headers adapted from Blender-DDS-Addon.

Copyright (c) 2022-2025 matyalatte. MIT license, see licenses/Blender-DDS-Addon.txt.
"""

import ctypes as c
from enum import IntEnum


COMPRESSED_FORMATS = "ASTC 2D, BC1/BC2/BC3/BC7 UNORM and sRGB, plus BC4/BC5 UNORM"
SUPPORTED_FORMATS = f"Supported DDS formats include {COMPRESSED_FORMATS} and legacy RGB/RGBA."

# ASTC DDS format IDs follow the reserved DXGI assignments used by texture tools.
ASTC_BLOCK_SIZES = (
    (4, 4), (5, 4), (5, 5), (6, 5), (6, 6), (8, 5), (8, 6),
    (8, 8), (10, 5), (10, 6), (10, 8), (10, 10), (12, 10), (12, 12),
)


class Format(IntEnum):
    ASTC_4X4_UNORM = 134
    ASTC_4X4_UNORM_SRGB = 135
    ASTC_5X4_UNORM = 138
    ASTC_5X4_UNORM_SRGB = 139
    ASTC_5X5_UNORM = 142
    ASTC_5X5_UNORM_SRGB = 143
    ASTC_6X5_UNORM = 146
    ASTC_6X5_UNORM_SRGB = 147
    ASTC_6X6_UNORM = 150
    ASTC_6X6_UNORM_SRGB = 151
    ASTC_8X5_UNORM = 154
    ASTC_8X5_UNORM_SRGB = 155
    ASTC_8X6_UNORM = 158
    ASTC_8X6_UNORM_SRGB = 159
    ASTC_8X8_UNORM = 162
    ASTC_8X8_UNORM_SRGB = 163
    ASTC_10X5_UNORM = 166
    ASTC_10X5_UNORM_SRGB = 167
    ASTC_10X6_UNORM = 170
    ASTC_10X6_UNORM_SRGB = 171
    ASTC_10X8_UNORM = 174
    ASTC_10X8_UNORM_SRGB = 175
    ASTC_10X10_UNORM = 178
    ASTC_10X10_UNORM_SRGB = 179
    ASTC_12X10_UNORM = 182
    ASTC_12X10_UNORM_SRGB = 183
    ASTC_12X12_UNORM = 186
    ASTC_12X12_UNORM_SRGB = 187
    BC1_UNORM = 71
    BC1_SRGB = 72
    BC2_UNORM = 74
    BC2_SRGB = 75
    BC3_UNORM = 77
    BC3_SRGB = 78
    BC4_UNORM = 80
    BC5_UNORM = 83
    BC7_UNORM = 98
    BC7_SRGB = 99
    # Internal identifiers for legacy mask-based formats, not DXGI values.
    RGB8 = -1
    RGBA8 = -2

    @property
    def is_raw(self):
        return self in (Format.RGB8, Format.RGBA8)

    @property
    def is_astc(self):
        return self >= Format.ASTC_4X4_UNORM

    @property
    def srgb(self):
        return self.name.endswith("_SRGB")

    @property
    def block_bytes(self):
        if self.is_raw:
            return 3 if self == Format.RGB8 else 4
        return 8 if self in (Format.BC1_UNORM, Format.BC1_SRGB, Format.BC4_UNORM) else 16

    @property
    def block_size(self):
        if self.is_astc:
            return ASTC_BLOCK_SIZES[(self - Format.ASTC_4X4_UNORM) // 4]
        return (1, 1) if self.is_raw else (4, 4)

    def blocks(self, width, height):
        x, y = self.block_size
        return (width + x - 1) // x, (height + y - 1) // y


class DDSPixelFormat(c.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("size", c.c_uint32),
        ("flags", c.c_uint32),
        ("fourCC", c.c_char * 4),
        ("bit_count", c.c_uint32),
        ("bit_mask", c.c_uint32 * 4),
    ]


class DX10Header(c.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("dxgi_format", c.c_uint32),
        ("resource_dimension", c.c_uint32),
        ("misc_flags", c.c_uint32),
        ("array_size", c.c_uint32),
        ("misc_flags2", c.c_uint32),
    ]


class DDSHeader(c.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("magic", c.c_char * 4),
        ("head_size", c.c_uint32),
        ("flags", c.c_uint32),
        ("height", c.c_uint32),
        ("width", c.c_uint32),
        ("pitch_or_linear_size", c.c_uint32),
        ("depth", c.c_uint32),
        ("mipmap_num", c.c_uint32),
        ("reserved", c.c_uint32 * 9),
        ("tool_name", c.c_char * 4),
        ("channel_layout", c.c_char * 4),
        ("pixel_format", DDSPixelFormat),
        ("caps", c.c_uint32),
        ("caps2", c.c_uint32),
        ("reserved2", c.c_uint32 * 3),
    ]


def mip_sizes(width, height, count, format=Format.ASTC_5X5_UNORM):
    """Yield dimensions and payload size for each mip, largest first."""
    for _ in range(count):
        blocks_wide, blocks_high = format.blocks(width, height)
        yield width, height, blocks_wide * blocks_high * format.block_bytes
        width, height = max(1, width // 2), max(1, height // 2)


CHANNEL_LAYOUTS = {b"L": "L", b"LA": "LA", b"RGB": "RGB", b"RGBA": "RGBA"}
LEGACY_FORMATS = {
    b"AS44": Format.ASTC_4X4_UNORM,
    b"AS55": Format.ASTC_5X5_UNORM,
    b"AS66": Format.ASTC_6X6_UNORM,
    b"AS85": Format.ASTC_8X5_UNORM,
    b"AS86": Format.ASTC_8X6_UNORM,
    b"BC7L": Format.BC7_UNORM,
    b"BC7 ": Format.BC7_UNORM,
    b"BC7": Format.BC7_UNORM,
    b"DXT1": Format.BC1_UNORM,
    b"DXT3": Format.BC2_UNORM,
    b"DXT5": Format.BC3_UNORM,
    b"ATI1": Format.BC4_UNORM,
    b"BC4U": Format.BC4_UNORM,
    b"ATI2": Format.BC5_UNORM,
    b"BC5U": Format.BC5_UNORM,
    b"3DC2": Format.BC5_UNORM,
}
LEGACY_OUTPUT = {
    Format.BC1_UNORM: b"DXT1", Format.BC2_UNORM: b"DXT3", Format.BC3_UNORM: b"DXT5",
    Format.BC4_UNORM: b"BC4U", Format.BC5_UNORM: b"BC5U",
}

# Legacy DDS masks describe the 24-bit or 32-bit little-endian pixel word.
RAW_MASKS = {
    (24, 0xFF0000, 0xFF00, 0xFF, 0): ("BGR", Format.RGB8),
    (24, 0xFF, 0xFF00, 0xFF0000, 0): ("RGB", Format.RGB8),
    (32, 0xFF0000, 0xFF00, 0xFF, 0xFF000000): ("BGRA", Format.RGBA8),
    (32, 0xFF, 0xFF00, 0xFF0000, 0xFF000000): ("RGBA", Format.RGBA8),
    (32, 0xFF0000, 0xFF00, 0xFF, 0): ("BGRX", Format.RGB8),
    (32, 0xFF, 0xFF00, 0xFF0000, 0): ("RGBX", Format.RGB8),
}


def write_header(file, width, height, count, format, mode):
    header = DDSHeader()
    header.magic = b"DDS "
    header.head_size = 124
    header.flags = 0x1007 | (0x8 if format.is_raw else 0x80000)
    header.caps = 0x1000  # TEXTURE
    if count > 1:
        header.flags |= 0x20000  # MIPMAPCOUNT
        header.caps |= 0x400008  # COMPLEX | MIPMAP
    header.width, header.height = width, height
    header.mipmap_num = count
    if format.is_raw:
        alpha = format == Format.RGBA8
        header.pitch_or_linear_size = width * format.block_bytes
        header.pixel_format = DDSPixelFormat(
            32, 0x40 | int(alpha), b"", format.block_bytes * 8,
            (c.c_uint32 * 4)(0xFF0000, 0xFF00, 0xFF, 0xFF000000 if alpha else 0),
        )
    else:
        header.pitch_or_linear_size = next(mip_sizes(width, height, 1, format))[2]
        header.pixel_format = DDSPixelFormat(32, 4, LEGACY_OUTPUT.get(format, b"DX10"))

    # Record the PNG layout for round trips.
    header.tool_name = b"DDSW"
    header.channel_layout = mode.encode("ascii")
    alpha_mode = 1 if "A" in mode else 3  # straight or opaque
    file.write(header)
    if header.pixel_format.fourCC == b"DX10":
        file.write(DX10Header(format, 3, 0, 1, alpha_mode))


def read_header(file):
    return read_texture_header(file)[:5]


def read_texture_header(file):
    header = DDSHeader()
    if (file.readinto(header) != c.sizeof(header)
            or header.magic != b"DDS " or header.head_size != 124
            or header.pixel_format.size != 32):
        raise ValueError("Invalid DDS header.")
    if (header.depth > 1 or header.flags & 0x800000
            or header.caps2 & 0x20FE00):
        raise ValueError("Only single 2D DDS textures are supported.")

    pixel_format = header.pixel_format
    raw_mode, pitch = None, 0
    if pixel_format.flags & 4 and pixel_format.fourCC == b"DX10":
        dx10 = DX10Header()
        if file.readinto(dx10) != c.sizeof(dx10):
            raise ValueError("Truncated DDS DX10 header.")
        if dx10.resource_dimension != 3 or dx10.array_size != 1 or dx10.misc_flags & 4:
            raise ValueError("Only single 2D DDS textures are supported.")
        try:
            format = Format(dx10.dxgi_format)
        except ValueError as error:
            raise ValueError(f"Unsupported DDS compression format (DXGI {dx10.dxgi_format}). {SUPPORTED_FORMATS}") from error
        if (dx10.misc_flags2 & 7 == 2
                and format in (Format.BC2_UNORM, Format.BC2_SRGB, Format.BC3_UNORM, Format.BC3_SRGB)):
            raise ValueError("Premultiplied BC2/BC3 DDS alpha is unsupported.")
        mode = "RGB" if dx10.misc_flags2 & 7 == 3 else "RGBA"
    elif pixel_format.flags & 4 and pixel_format.fourCC in LEGACY_FORMATS:
        format, mode = LEGACY_FORMATS[pixel_format.fourCC], "RGBA"
    elif pixel_format.flags & 0x40 and not pixel_format.flags & 4:
        masks = tuple(pixel_format.bit_mask)
        if not pixel_format.flags & 1:
            masks = (*masks[:3], 0)
        raw = RAW_MASKS.get((pixel_format.bit_count, *masks))
        if raw is None or (pixel_format.flags & 1 and not masks[3]):
            raise ValueError(f"Unsupported uncompressed DDS pixel layout. {SUPPORTED_FORMATS}")
        raw_mode, format = raw
        mode = "RGBA" if format == Format.RGBA8 else "RGB"
        pitch = header.pitch_or_linear_size if header.flags & 8 else 0
    else:
        detected = (f" (FourCC {pixel_format.fourCC!r})" if pixel_format.flags & 4
                    else " (no supported block compression)")
        raise ValueError(f"Unsupported DDS compression format{detected}. {SUPPORTED_FORMATS}")

    if raw_mode is None and header.tool_name == b"DDSW":
        mode = CHANNEL_LAYOUTS.get(header.channel_layout, mode)
    if format == Format.BC4_UNORM:
        mode = "L"
    elif format == Format.BC5_UNORM:
        mode = "RGB"

    width, height = header.width, header.height
    count = header.mipmap_num or 1
    if not (0 < width < 2**24 and 0 < height < 2**24):
        raise ValueError("Invalid DDS dimensions.")
    if count > max(width, height).bit_length():
        raise ValueError("Invalid DDS mipmap count.")
    return width, height, count, format, mode, raw_mode, pitch
