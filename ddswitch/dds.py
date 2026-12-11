"""2D ASTC DDS headers adapted from Blender-DDS-Addon.

Copyright (c) 2022-2025 matyalatte. MIT license, see licenses/Blender-DDS-Addon.txt.
"""

import ctypes as c
from enum import IntEnum


class Format(IntEnum):
    ASTC_5X5_UNORM = 142
    ASTC_5X5_UNORM_SRGB = 143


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


def mip_sizes(width, height, count):
    """Yield dimensions and payload size for each mip, largest first."""
    for _ in range(count):
        yield width, height, ((width + 4) // 5) * ((height + 4) // 5) * 16
        width, height = max(1, width // 2), max(1, height // 2)


CHANNEL_LAYOUTS = {b"L": "L", b"LA": "LA", b"RGB": "RGB", b"RGBA": "RGBA"}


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
    header.pitch_or_linear_size = next(mip_sizes(width, height, 1))[2]
    header.mipmap_num = count
    header.pixel_format = DDSPixelFormat(32, 4, b"DX10")

    # ASTC stores RGBA. Record the original PNG layout for round trips.
    header.tool_name = b"DDSW"
    header.channel_layout = mode.encode("ascii")
    alpha_mode = 1 if "A" in mode else 3  # straight or opaque
    file.write(header)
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
        if dx10.dxgi_format not in (Format.ASTC_5X5_UNORM, Format.ASTC_5X5_UNORM_SRGB):
            raise ValueError("DDS format must be ASTC 5×5 UNORM or UNORM sRGB.")
        format = Format(dx10.dxgi_format)
        mode = "RGB" if dx10.misc_flags2 & 7 == 3 else "RGBA"
        if header.tool_name == b"DDSW":
            mode = CHANNEL_LAYOUTS.get(header.channel_layout, mode)
    elif pixel_format.flags & 4 and pixel_format.fourCC == b"AS55":
        format, mode = Format.ASTC_5X5_UNORM, "RGBA"
    else:
        raise ValueError("DDS format must be ASTC 5×5 UNORM or UNORM sRGB.")

    width, height = header.width, header.height
    count = header.mipmap_num or 1
    if not (0 < width < 2**24 and 0 < height < 2**24):
        raise ValueError("Invalid DDS dimensions for ASTC.")
    if count > max(width, height).bit_length():
        raise ValueError("Invalid DDS mipmap count.")
    return width, height, count, format, mode
