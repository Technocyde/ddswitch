"""Read and replace supported Orin textures in BNTX containers."""

import struct
from pathlib import Path
from tempfile import TemporaryDirectory

import zstandard
from PIL import Image, ImageChops

from .conversion import (
    _choose_output, _encoder, _png_pixels, _publish_output, _remap_channels,
    decode_level, encode_level, resize_channel, save_png,
)
from .dds import ASTC_BLOCK_SIZES, Format


BNTX_FORMATS = {
    0x1a01: Format.BC1_UNORM,
    0x1a06: Format.BC1_SRGB,
    0x1c01: Format.BC3_UNORM,
    0x1c06: Format.BC3_SRGB,
    0x1d01: Format.BC4_UNORM,
    0x1e01: Format.BC5_UNORM,
    0x2001: Format.BC7_UNORM,
    0x2006: Format.BC7_SRGB,
}
for index in range(len(ASTC_BLOCK_SIZES)):
    surface = (0x2d + index) << 8
    dxgi = Format.ASTC_4X4_UNORM + 4 * index
    BNTX_FORMATS[surface | 1] = Format(dxgi)
    BNTX_FORMATS[surface | 6] = Format(dxgi + 1)


def _unpack(data, fmt, offset):
    try:
        return struct.unpack_from(fmt, data, offset)
    except struct.error as error:
        raise ValueError("Truncated BNTX metadata.") from error


def _align(value, alignment):
    return (value + alignment - 1) // alignment * alignment


def _address(x, y, pitch, block_height):
    # Block height counts vertically stacked 64-byte × 8-row GOBs.
    block_rows = 8 * block_height
    return ((y // block_rows) * pitch * block_rows
            + (x // 64) * 512 * block_height + ((y % block_rows) // 8) * 512
            + ((x % 64) // 32) * 256 + ((y % 8) // 4) * 128
            + ((x % 32) // 16) * 64 + (y % 4) * 16 + x % 16)


class Texture:
    def __init__(self, source, dictionary=None):
        self.source = Path(source)
        raw = self.source.read_bytes()
        self.compressed = self.source.name.lower().endswith(".zs")
        self.dictionary = None
        if self.compressed:
            try:
                params = zstandard.get_frame_parameters(raw)
                if params.dict_id:
                    if not dictionary:
                        raise ValueError(f"Zstandard dictionary {params.dict_id} is required. Select its directory in Settings.")
                    location = Path(dictionary)
                    candidates = sorted(location.iterdir()) if location.is_dir() else [location]
                    for candidate in candidates:
                        if not candidate.is_file():
                            continue
                        try:
                            possible = zstandard.ZstdCompressionDict(candidate.read_bytes())
                            if possible.dict_id() == params.dict_id:
                                self.dictionary = possible
                                break
                        except (OSError, zstandard.ZstdError):
                            continue
                    if self.dictionary is None:
                        raise ValueError(f"Zstandard dictionary {params.dict_id} was not found in the selected directory.")
                decompressor = zstandard.ZstdDecompressor(dict_data=self.dictionary)
                with decompressor.stream_reader(raw) as reader:
                    raw = reader.read()
            except zstandard.ZstdError as error:
                raise ValueError(f"Cannot decompress BNTX: {error}") from error
        self.data = raw
        if len(raw) < 0x58 or raw[:4] != b"BNTX" or raw[0x20:0x24] != b"Ounc":
            raise ValueError("Only little-endian Orin BNTX containers are supported.")
        if raw[12:14] != b"\xff\xfe" or _unpack(raw, "<I", 0x24)[0] != 1:
            raise ValueError("Only single-texture BNTX containers are supported.")
        table = _unpack(raw, "<Q", 0x28)[0]
        brti = _unpack(raw, "<Q", table)[0]
        if raw[brti:brti + 4] != b"BRTI" or brti + 0x90 > len(raw):
            raise ValueError("Invalid BNTX texture header.")
        self.width, self.height, depth, arrays = _unpack(raw, "<4I", brti + 0x24)
        self.mips = _unpack(raw, "<H", brti + 0x16)[0]
        fmt = _unpack(raw, "<I", brti + 0x1c)[0]
        height_log2, layout = _unpack(raw, "<II", brti + 0x34)
        size, alignment = _unpack(raw, "<II", brti + 0x50)
        self.selectors = tuple(raw[brti + 0x58:brti + 0x5c])
        dimension = _unpack(raw, "<I", brti + 0x5c)[0]
        if fmt not in BNTX_FORMATS:
            raise ValueError(
                f"Unsupported BNTX compression format 0x{fmt:04X}. "
                "Supported formats: ASTC 2D, BC1/BC3/BC7 UNORM and sRGB, plus BC4/BC5 UNORM."
            )
        if (not self.width or not self.height or depth != 1 or arrays != 1
                or dimension != 1
                or not self.mips or self.mips > max(self.width, self.height).bit_length()):
            raise ValueError("Only single 2D BNTX textures with valid mip counts are supported.")
        if layout != 0x100c9 or height_log2 > 5 or raw[brti + 0x10:brti + 0x12] != b"\x09\x02":
            raise ValueError("Unsupported Orin texture layout or block height.")
        if not alignment or alignment & (alignment - 1) or any(s > 5 for s in self.selectors):
            raise ValueError("Unsupported BNTX alignment or channel selectors.")
        self.format = BNTX_FORMATS[fmt]
        if self.format == Format.BC4_UNORM and any(s > 2 for s in self.selectors):
            raise ValueError("BC4 BNTX selectors must reference red or a constant.")
        mip_table = _unpack(raw, "<Q", brti + 0x70)[0]
        self.offsets = _unpack(raw, f"<{self.mips}Q", mip_table)
        self.sizes = []
        self.block_heights = []
        for level, offset in enumerate(self.offsets):
            width = max(1, self.width >> level)
            height = max(1, self.height >> level)
            bw, bh = self.format.blocks(width, height)
            # Small mips use the next power of two in GOB rows, capped at the base height.
            gob_rows = _align(bh, 8) // 8
            block_height = 1 << min(height_log2, (gob_rows - 1).bit_length())
            self.block_heights.append(block_height)
            size_mip = _align(bw * self.format.block_bytes, 64) * _align(bh, 8 * block_height)
            self.sizes.append(size_mip)
            if offset % alignment or offset + size_mip > len(raw):
                raise ValueError("Invalid BNTX mip offset or size.")
            if level and offset != _align(self.offsets[level - 1] + self.sizes[level - 1], alignment):
                raise ValueError("Unsupported BNTX mip alignment.")
        if self.offsets[-1] + self.sizes[-1] - self.offsets[0] != size:
            raise ValueError("Unsupported BNTX texture payload size.")

    def _block_positions(self, level):
        width, height = max(1, self.width >> level), max(1, self.height >> level)
        bw, bh = self.format.blocks(width, height)
        block_bytes = self.format.block_bytes
        pitch = _align(bw * block_bytes, 64)
        block_height = self.block_heights[level]
        for y in range(bh):
            for x in range(bw):
                yield self.offsets[level] + _address(x * block_bytes, y, pitch, block_height)

    def blocks(self, level):
        size = self.format.block_bytes
        return b"".join(self.data[pos:pos + size] for pos in self._block_positions(level))

    def extract(self, *, confirm_overwrite=None):
        destination = self.source.with_suffix(".png")
        output = _choose_output(destination, confirm_overwrite)
        if output is None:
            return None
        if Image.MAX_IMAGE_PIXELS and self.width * self.height > 2 * Image.MAX_IMAGE_PIXELS:
            raise ValueError("BNTX dimensions exceed the PNG image size limit.")
        with TemporaryDirectory(prefix="ddswitch-") as folder:
            temp = Path(folder)
            png = temp / "image.png"
            encoder = _encoder() if self.format.is_astc else None
            image = decode_level(self.blocks(0), self.width, self.height, self.format, temp, encoder)
            channels = ("0", "1", "R", "G", "B", "A")
            mapped = _remap_channels(image, tuple(channels[s] for s in self.selectors))
            save_png(mapped, png, self.format)
            return _publish_output(png, *output)

    def _replacement_channels(self, rgba):
        bands = rgba.split()
        # Opaque grayscale PNGs have no separate alpha information to pack
        # into BC4 when alpha and a colour output both point to stored red.
        grayscale_bc4 = (self.format == Format.BC4_UNORM
                         and bands[3].getextrema() == (255, 255)
                         and not ImageChops.difference(bands[0], bands[1]).getbbox()
                         and not ImageChops.difference(bands[0], bands[2]).getbbox())
        mapping = {}
        for index, selector in enumerate(self.selectors):
            # BC5 only stores red and green. Blue and alpha are implicit (0, 1).
            if selector < 2 or (self.format == Format.BC5_UNORM and selector > 3):
                continue
            channel = bands[index]
            if selector not in mapping:
                mapping[selector] = (index, channel)
                continue
            previous, existing = mapping[selector]
            if index == 3 and grayscale_bc4:
                continue
            if ImageChops.difference(existing, channel).getbbox():
                raise ValueError(
                    f"PNG channels {'RGBA'[previous]} and {'RGBA'[index]} disagree, "
                    "but the BNTX stores them in the same channel."
                )
        return mapping

    def replace(self, png, *, confirm_overwrite=None):
        destination = Path(png).with_name(self.source.name)
        output = _choose_output(destination, confirm_overwrite)
        if output is None:
            return None
        try:
            with Image.open(png, formats=["PNG"]) as image:
                if image.size != (self.width, self.height):
                    raise ValueError(
                        f"Dimension mismatch: expected {self.width} × {self.height} (BNTX), "
                        f"got {image.width} × {image.height} (PNG)."
                    )
                rgba = _png_pixels(image).convert("RGBA")
        except Image.DecompressionBombError as error:
            raise ValueError("PNG dimensions exceed the image size limit.") from error
        mapping = self._replacement_channels(rgba)
        with TemporaryDirectory(prefix="ddswitch-") as folder:
            temp = Path(folder)
            encoder = _encoder() if self.format.is_astc else None
            data = bytearray(self.data)
            block_bytes = self.format.block_bytes
            for level in range(self.mips):
                width, height = max(1, self.width >> level), max(1, self.height >> level)
                if self.format == Format.BC4_UNORM and 2 in mapping:
                    pixels = resize_channel(mapping[2][1], (width, height))
                else:
                    original = decode_level(self.blocks(level), width, height, self.format, temp, encoder)
                    bands = list(original.convert("RGBA").split())
                    for selector, (_, channel) in mapping.items():
                        linearize = self.format.srgb and selector != 5
                        bands[selector - 2] = resize_channel(channel, (width, height), linearize)
                    pixels = Image.merge("RGBA", bands)
                blocks = encode_level(pixels, self.format, temp, encoder)
                bw, bh = self.format.blocks(width, height)
                if len(blocks) != bw * bh * block_bytes:
                    raise RuntimeError("Unexpected compressed texture size.")
                for index, dst in enumerate(self._block_positions(level)):
                    src = index * block_bytes
                    data[dst:dst + block_bytes] = blocks[src:src + block_bytes]
            result = temp / ("converted.bntx.zs" if self.compressed else "converted.bntx")
            if self.compressed:
                result.write_bytes(zstandard.ZstdCompressor(level=10, dict_data=self.dictionary).compress(data))
            else:
                result.write_bytes(data)
            return _publish_output(result, *output)
