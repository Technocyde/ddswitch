"""Read and replace supported Orin ASTC textures in BNTX containers."""

import struct
from pathlib import Path
from tempfile import TemporaryDirectory

import zstandard
from PIL import Image

from .conversion import _astc_header, _encoder, _remap_channels, _run_encoder, _save_alongside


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
                or dimension != 1 or fmt not in (0x2f01, 0x2f06)
                or not self.mips or self.mips > max(self.width, self.height).bit_length()):
            raise ValueError("Only 2D ASTC 5×5 UNORM textures are supported.")
        if layout != 0x100c9 or raw[brti + 0x10:brti + 0x12] != b"\x09\x02":
            raise ValueError("Unsupported Orin texture layout or block height.")
        if not alignment or alignment & (alignment - 1) or any(s > 5 for s in self.selectors):
            raise ValueError("Unsupported BNTX alignment or channel selectors.")
        self.srgb = fmt == 0x2f06
        mip_table = _unpack(raw, "<Q", brti + 0x70)[0]
        self.offsets = _unpack(raw, f"<{self.mips}Q", mip_table)
        self.sizes = []
        for level, offset in enumerate(self.offsets):
            width = max(1, self.width >> level)
            height = max(1, self.height >> level)
            bw, bh = (width + 4) // 5, (height + 4) // 5
            size_mip = _align(bw * 16, 64) * _align(bh, 8)
            self.sizes.append(size_mip)
            if offset % alignment or offset + size_mip > len(raw):
                raise ValueError("Invalid BNTX mip offset or size.")
            if level and offset != _align(self.offsets[level - 1] + self.sizes[level - 1], alignment):
                raise ValueError("Unsupported BNTX mip alignment.")
        if self.offsets[-1] + self.sizes[-1] - self.offsets[0] != size:
            raise ValueError("Unsupported BNTX texture payload size.")

    def blocks(self, level):
        width, height = max(1, self.width >> level), max(1, self.height >> level)
        bw, bh = (width + 4) // 5, (height + 4) // 5
        pitch = _align(bw * 16, 64)
        payload = bytearray(bw * bh * 16)
        for y in range(bh):
            for x in range(bw):
                src = self.offsets[level] + _address(x * 16, y, pitch)
                dst = (y * bw + x) * 16
                payload[dst:dst + 16] = self.data[src:src + 16]
        return bytes(payload)

    def extract(self):
        with TemporaryDirectory(prefix="ddswitch-") as folder:
            temp = Path(folder)
            astc, png = temp / "image.astc", temp / "image.png"
            astc.write_bytes(_astc_header(self.width, self.height) + self.blocks(0))
            _run_encoder(_encoder(), "-ds" if self.srgb else "-dl", astc, png, "-silent")
            with Image.open(png) as image:
                channels = ("0", "1", "R", "G", "B", "A")
                mapped = _remap_channels(image, tuple(channels[s] for s in self.selectors))
            mapped.save(png)
            return _save_alongside(self.source, png)

    def replace(self, png):
        with Image.open(png, formats=["PNG"]) as image:
            if image.size != (self.width, self.height):
                raise ValueError("PNG dimensions must match the BNTX texture.")
            rgba = image.convert("RGBA")
        selected = [selector for selector in self.selectors if selector >= 2]
        if len(selected) != len(set(selected)):
            raise ValueError("Repeated BNTX channel selectors are unsupported for replacement.")
        # Preserve unmapped physical channels while assigning each referenced
        # physical channel from the first matching output channel.
        source_channels = rgba.split()
        mapping = {selector: source_channels[index]
                   for index, selector in reversed(list(enumerate(self.selectors)))
                   if selector >= 2}
        with TemporaryDirectory(prefix="ddswitch-") as folder:
            temp = Path(folder)
            astc, level_png = temp / "level.astc", temp / "level.png"
            encoder = _encoder()
            data = bytearray(self.data)
            for level, offset in enumerate(self.offsets):
                width, height = max(1, self.width >> level), max(1, self.height >> level)
                bw, bh = (width + 4) // 5, (height + 4) // 5
                original_astc = _astc_header(width, height) + self.blocks(level)
                astc.write_bytes(original_astc)
                _run_encoder(encoder, "-ds" if self.srgb else "-dl", astc, level_png, "-silent")
                with Image.open(level_png) as original:
                    bands = list(original.convert("RGBA").split())
                for selector, channel in mapping.items():
                    bands[selector - 2] = channel.resize((width, height), Image.Resampling.BOX)
                Image.merge("RGBA", bands).save(level_png)
                _run_encoder(encoder, "-cs" if self.srgb else "-cl",
                             level_png, astc, "5x5", "-medium", "-silent")
                blocks = astc.read_bytes()
                if blocks[:16] != _astc_header(width, height) or len(blocks) != 16 + bw * bh * 16:
                    raise RuntimeError("Unexpected ASTC encoder output.")
                pitch = _align(bw * 16, 64)
                for y in range(bh):
                    for x in range(bw):
                        src = 16 + (y * bw + x) * 16
                        dst = offset + _address(x * 16, y, pitch)
                        data[dst:dst + 16] = blocks[src:src + 16]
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
