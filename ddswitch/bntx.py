"""Read and replace supported Orin textures in BNTX containers."""

import struct
from pathlib import Path
from tempfile import TemporaryDirectory

import zstandard
from PIL import Image, ImageChops

from .conversion import (
    _encoder, _png_pixels, _remap_channels, _save_alongside,
    decode_level, encode_level, resize_channel, save_png,
)
from .dds import Format


BNTX_FORMATS = {
    0x2f01: Format.ASTC_5X5_UNORM,
    0x2f06: Format.ASTC_5X5_UNORM_SRGB,
    0x1a01: Format.BC1_UNORM,
    0x1a06: Format.BC1_SRGB,
    0x1d01: Format.BC4_UNORM,
}


def _unpack(data, fmt, offset):
    try:
        return struct.unpack_from(fmt, data, offset)
    except struct.error as error:
        raise ValueError("Truncated BNTX metadata.") from error


def _align(value, alignment):
    return (value + alignment - 1) // alignment * alignment


def _address(x, y, pitch):
    return ((y // 8) * pitch * 8 + (x // 64) * 512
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
        layout = _unpack(raw, "<I", brti + 0x38)[0]
        size, alignment = _unpack(raw, "<II", brti + 0x50)
        self.selectors = tuple(raw[brti + 0x58:brti + 0x5c])
        dimension = _unpack(raw, "<I", brti + 0x5c)[0]
        if (not self.width or not self.height or depth != 1 or arrays != 1
                or dimension != 1 or fmt not in BNTX_FORMATS
                or not self.mips or self.mips > max(self.width, self.height).bit_length()):
            raise ValueError("Only 2D ASTC 5×5, BC1 and BC4 UNORM textures are supported.")
        if layout != 0x100c9 or raw[brti + 0x10:brti + 0x12] != b"\x09\x02":
            raise ValueError("Unsupported Orin texture layout or block height.")
        if not alignment or alignment & (alignment - 1) or any(s > 5 for s in self.selectors):
            raise ValueError("Unsupported BNTX alignment or channel selectors.")
        self.format = BNTX_FORMATS[fmt]
        if self.format == Format.BC4_UNORM and any(s > 2 for s in self.selectors):
            raise ValueError("BC4 BNTX selectors must reference red or a constant.")
        mip_table = _unpack(raw, "<Q", brti + 0x70)[0]
        self.offsets = _unpack(raw, f"<{self.mips}Q", mip_table)
        self.sizes = []
        for level, offset in enumerate(self.offsets):
            width = max(1, self.width >> level)
            height = max(1, self.height >> level)
            bw, bh = self.format.blocks(width, height)
            size_mip = _align(bw * self.format.block_bytes, 64) * _align(bh, 8)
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
        for y in range(bh):
            for x in range(bw):
                yield self.offsets[level] + _address(x * block_bytes, y, pitch)

    def blocks(self, level):
        size = self.format.block_bytes
        return b"".join(self.data[pos:pos + size] for pos in self._block_positions(level))

    def extract(self):
        with TemporaryDirectory(prefix="ddswitch-") as folder:
            temp = Path(folder)
            png = temp / "image.png"
            encoder = _encoder() if self.format.is_astc else None
            image = decode_level(self.blocks(0), self.width, self.height, self.format, temp, encoder)
            channels = ("0", "1", "R", "G", "B", "A")
            mapped = _remap_channels(image, tuple(channels[s] for s in self.selectors))
            save_png(mapped, png, self.format)
            return _save_alongside(self.source, png)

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
            if selector < 2:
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

    def replace(self, png):
        with Image.open(png, formats=["PNG"]) as image:
            if image.size != (self.width, self.height):
                raise ValueError("PNG dimensions must match the BNTX texture.")
            rgba = _png_pixels(image).convert("RGBA")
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
                        linearize = self.format == Format.BC1_SRGB and selector != 5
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
            # _save_alongside uses only the final suffix; preserve the full extension.
            base = self.source.name[:-8] if self.compressed else self.source.stem
            index = 1
            while True:
                name = f"{base} ({index})" + (".bntx.zs" if self.compressed else ".bntx")
                target = Path(png).with_name(name)
                try:
                    output = target.open("xb")
                except FileExistsError:
                    index += 1
                    continue
                try:
                    with output:
                        output.write(result.read_bytes())
                except BaseException:
                    target.unlink(missing_ok=True)
                    raise
                return target
