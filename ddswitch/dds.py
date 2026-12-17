"""DDS headers adapted from Blender-DDS-Addon.

Copyright (c) 2022-2025 matyalatte. MIT license, see licenses/Blender-DDS-Addon.txt.
"""

import ctypes as c
from enum import IntEnum


SUPPORTED_FORMATS = "Supported formats: ASTC 5×5 UNORM/sRGB, BC1 UNORM/sRGB and BC4 UNORM."


class Format(IntEnum):
    ASTC_5X5_UNORM = 142
    ASTC_5X5_UNORM_SRGB = 143
    BC1_UNORM = 71
    BC1_SRGB = 72
    BC4_UNORM = 80

    @property
    def is_astc(self):
        return self in (Format.ASTC_5X5_UNORM, Format.ASTC_5X5_UNORM_SRGB)

    @property
    def srgb(self):
        return self in (Format.ASTC_5X5_UNORM_SRGB, Format.BC1_SRGB)

    @property
    def block_bytes(self):
        return 16 if self.is_astc else 8

    def blocks(self, width, height):
        edge = 5 if self.is_astc else 4
        return (width + edge - 1) // edge, (height + edge - 1) // edge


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
    b"AS55": Format.ASTC_5X5_UNORM,
    b"DXT1": Format.BC1_UNORM,
    b"ATI1": Format.BC4_UNORM,
    b"BC4U": Format.BC4_UNORM,
}
LEGACY_OUTPUT = {Format.BC1_UNORM: b"DXT1", Format.BC4_UNORM: b"BC4U"}


def write_header(file, width, height, count, format, mode):
    header = DDSHeader()
    header.magic = b"DDS "
    header.head_size = 124
    header.flags = 0x81007  # CAPS | HEIGHT | WIDTH | PIXELFORMAT | LINEARSIZE
    header.caps = 0x1000  # TEXTURE
    if count > 1:
        header.flags |= 0x20000  # MIPMAPCOUNT
        header.caps |= 0x400008  # COMPLEX | MIPMAP
    header.width, header.height = width, height
    header.pitch_or_linear_size = next(mip_sizes(width, height, 1, format))[2]
    header.mipmap_num = count
    fourcc = LEGACY_OUTPUT.get(format, b"DX10")
    header.pixel_format = DDSPixelFormat(32, 4, fourcc)

    # Record the PNG layout for round trips.
    header.tool_name = b"DDSW"
    header.channel_layout = mode.encode("ascii")
    alpha_mode = 1 if "A" in mode else 3  # straight or opaque
    file.write(header)
    if fourcc == b"DX10":
        file.write(DX10Header(format, 3, 0, 1, alpha_mode))


def read_header(file):
    header = DDSHeader()
    if (file.readinto(header) != c.sizeof(header)
            or header.magic != b"DDS " or header.head_size != 124
            or header.pixel_format.size != 32):
        raise ValueError("Invalid DDS header.")
    if (header.depth > 1 or header.flags & 0x800000
            or header.caps2 & 0x20FE00):
        raise ValueError("Only single 2D DDS textures are supported.")

    pixel_format = header.pixel_format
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
        mode = "RGB" if dx10.misc_flags2 & 7 == 3 else "RGBA"
    elif pixel_format.flags & 4 and pixel_format.fourCC in LEGACY_FORMATS:
        format, mode = LEGACY_FORMATS[pixel_format.fourCC], "RGBA"
    else:
        detected = (f" (FourCC {pixel_format.fourCC!r})" if pixel_format.flags & 4
                    else " (no supported block compression)")
        raise ValueError(f"Unsupported DDS compression format{detected}. {SUPPORTED_FORMATS}")

    if header.tool_name == b"DDSW":
        mode = CHANNEL_LAYOUTS.get(header.channel_layout, mode)
    if format == Format.BC4_UNORM:
        mode = "L"

    width, height = header.width, header.height
    count = header.mipmap_num or 1
    if not (0 < width < 2**24 and 0 < height < 2**24):
        raise ValueError("Invalid DDS dimensions.")
    if count > max(width, height).bit_length():
        raise ValueError("Invalid DDS mipmap count.")
    return width, height, count, format, mode
