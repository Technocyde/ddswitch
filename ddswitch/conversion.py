"""PNG and DDS conversion independent of Qt."""

from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory

import ispc_texcomp
from PIL import Image, ImageChops, PngImagePlugin

from .dds import Format, mip_sizes, read_texture_header, write_header

IDENTITY_MAPPING = tuple("RGBA")
CHANNEL_SOURCES = (*IDENTITY_MAPPING, "0", "1")
BC_ALPHA_CODECS = {
    Format.BC2_UNORM: "DXT3", Format.BC2_SRGB: "DXT3",
    Format.BC3_UNORM: "DXT5", Format.BC3_SRGB: "DXT5",
}


def _encoder():
    name = "astcenc-none.exe" if os.name == "nt" else "astcenc-none"
    bundled = Path(__file__).resolve().parent / "bin" / name
    if bundled.is_file():
        return str(bundled)
    if os.name == "nt":
        packaged_sse2 = bundled.with_name("astcenc-sse2.exe")
        if packaged_sse2.is_file():
            return str(packaged_sse2)
    build = Path(__file__).resolve().parent.parent / "build" / "astcenc" / "Source"
    for candidate in (build / name, build / "Release" / name):
        if candidate.is_file():
            return str(candidate)
    for candidate in ("astcenc", "astcenc-native", "astcenc-avx2", "astcenc-sse4.1",
                      "astcenc-neon", "astcenc-sse2", "astcenc-none"):
        executable = shutil.which(candidate)
        if executable:
            return executable
    raise RuntimeError("astcenc was not found. See the README for setup.")


def _run_encoder(encoder, *args):
    flags, cwd = 0, None
    if os.name == "nt":
        flags = subprocess.CREATE_NO_WINDOW
        # astcenc uses narrow arguments on Windows. Keep Unicode temporary
        # directory names in the working directory passed to CreateProcessW.
        paths = [arg for arg in args if isinstance(arg, Path)]
        if paths and all(path.parent == paths[0].parent for path in paths):
            cwd = paths[0].parent
            args = tuple(arg.name if isinstance(arg, Path) else arg for arg in args)
    result = subprocess.run(
        [encoder, *map(str, args)], capture_output=True, text=True,
        errors="replace", creationflags=flags, cwd=cwd,
    )
    if result.returncode:
        details = (result.stderr or result.stdout).strip()
        raise RuntimeError(details or f"astcenc exited with code {result.returncode}.")


def _astc_header(width, height, format):
    # ARM's .astc file header (magic, block dimensions, 24-bit image dimensions).
    return (b"\x13\xab\xa1\x5c" + bytes((*format.block_size, 1))
            + width.to_bytes(3, "little") + height.to_bytes(3, "little")
            + b"\x01\x00\x00")


def _png_pixels(image):
    has_alpha = "A" in image.getbands() or "transparency" in image.info
    grayscale = image.mode in ("1", "L", "LA", "I", "I;16")
    if image.mode in ("I", "I;16"):
        # Scale 16-bit grayscale samples before converting to 8-bit LDR.
        return image.point(lambda value: value * (1 / 256)).convert("L")
    if grayscale:
        if has_alpha:
            return image.convert("RGBA").convert("LA")
        return image.convert("L")
    return image.convert("RGBA" if has_alpha else "RGB")


def _keyed_16_bit_pixels(image, file, use_alpha):
    """Recover the exact transparency mask before remapping 16-bit PNGs."""
    key = image.info["transparency"]
    if isinstance(key, int):
        pixels = _png_pixels(image)
        if not use_alpha:
            return pixels
        raw = image.convert("I;16").tobytes()
        low_channels = (Image.frombytes("L", image.size, raw[::2]),)
        keys = (key,)
    else:
        pixels = image.convert("RGB")
        if not use_alpha:
            return pixels
        file.seek(0)
        with Image.open(file, formats=["PNG"]) as low:
            # Decode the same RGB16 rows using the opposite byte order so
            # Pillow retains the low bytes that its normal RGB decode drops.
            codec, bounds, offset, _ = low.tile[0]
            low.tile[0] = (codec, bounds, offset, "RGB;16L")
            low_channels = low.split()
        keys = key

    alpha = Image.new("L", image.size, 0)
    for high, low, value in zip(pixels.split(), low_channels, keys):
        high_byte, low_byte = divmod(value, 256)
        high_mask = high.point(lambda sample: 0 if sample == high_byte else 255)
        low_mask = low.point(lambda sample: 0 if sample == low_byte else 255)
        alpha = ImageChops.lighter(alpha, ImageChops.lighter(high_mask, low_mask))
    pixels.putalpha(alpha)
    return pixels


def _remap_channels(pixels, channel_mapping):
    channels = dict(zip(IDENTITY_MAPPING, pixels.convert("RGBA").split()))
    for source in set(channel_mapping) - channels.keys():
        channels[source] = Image.new("L", pixels.size, 0 if source == "0" else 255)
    return Image.merge("RGBA", [channels[source] for source in channel_mapping])


def _encode_astc_png(png, astc, width, height, size, format, encoder):
    block_width, block_height = format.block_size
    _run_encoder(encoder, "-cs" if format.srgb else "-cl",
                 png, astc, f"{block_width}x{block_height}", "-medium", "-silent")
    data = astc.read_bytes()
    if len(data) != 16 + size or data[:16] != _astc_header(width, height, format):
        raise RuntimeError("Unexpected ASTC encoder output.")
    return data[16:]


def _encode_bc7(pixels):
    rgba = pixels.convert("RGBA")
    width, height = rgba.size
    padded_width, padded_height = (width + 3) & ~3, (height + 3) & ~3
    if rgba.size != (padded_width, padded_height):
        # ISPC requires full blocks. Extend the right and bottom edge texels.
        padded = Image.new("RGBA", (padded_width, padded_height))
        padded.paste(rgba)
        if padded_width != width:
            right = rgba.crop((width - 1, 0, width, height))
            padded.paste(right.resize((padded_width - width, height), Image.Resampling.NEAREST), (width, 0))
        if padded_height != height:
            bottom = padded.crop((0, height - 1, padded_width, height))
            padded.paste(bottom.resize((padded_width, padded_height - height), Image.Resampling.NEAREST), (0, height))
        rgba = padded
    profile = "basic" if rgba.getchannel("A").getextrema() == (255, 255) else "alpha_basic"
    surface = ispc_texcomp.RGBASurface(rgba.tobytes(), padded_width, padded_height)
    return ispc_texcomp.compress_blocks_bc7(surface, ispc_texcomp.BC7EncSettings.from_profile(profile))


def _encode_bc2(rgba, encoded):
    # Pillow 13.0 packs unquantized alpha into the 4-bit BC2 fields. Reuse its
    # opaque colour blocks and write the explicit alpha nibbles from the spec.
    rgba.convert("RGB").save(encoded, format="DDS", pixel_format="DXT3")
    data = bytearray(encoded.getvalue()[128:])
    alpha = rgba.getchannel("A")
    if alpha.getextrema() == (255, 255):
        return data
    samples = alpha.point([(value + 8) // 17 for value in range(256)]).tobytes()
    width, height = rgba.size
    offset = 0
    for y in range(0, height, 4):
        for x in range(0, width, 4):
            rows = (samples[row * width + x:row * width + min(x + 4, width)].ljust(4, b"\0")
                    for row in range(y, min(y + 4, height)))
            tile = b"".join(rows).ljust(16, b"\0")
            data[offset:offset + 8] = bytes(lo | (hi << 4) for lo, hi in zip(tile[::2], tile[1::2]))
            offset += 16
    return data


def encode_level(pixels, format, temp, encoder):
    width, height = pixels.size
    if format == Format.RGB8:
        return pixels.convert("RGB").tobytes("raw", "BGR")
    if format == Format.RGBA8:
        return pixels.convert("RGBA").tobytes("raw", "BGRA")
    if format.is_astc:
        png = temp / "level.png"
        rgba = pixels.convert("RGBA")
        rgba.info.clear()
        rgba.save(png)
        size = next(mip_sizes(width, height, 1, format))[2]
        return _encode_astc_png(png, temp / "level.astc", width, height, size, format, encoder)

    if format in (Format.BC7_UNORM, Format.BC7_SRGB):
        return _encode_bc7(pixels)

    with BytesIO() as encoded:
        if format == Format.BC4_UNORM:
            red = pixels if pixels.mode == "L" else pixels.getchannel("R")
            # Pillow's BC5 encoder emits two BC4 UNORM blocks, red first.
            red.convert("RGB").save(encoded, format="DDS", pixel_format="BC5")
            blocks = encoded.getvalue()[148:]
            return b"".join(blocks[i:i + 8] for i in range(0, len(blocks), 16))
        if format == Format.BC5_UNORM:
            pixels.convert("RGB").save(encoded, format="DDS", pixel_format="BC5")
            return encoded.getvalue()[148:]
        rgba = pixels.convert("RGBA")
        codec = BC_ALPHA_CODECS.get(format, "DXT1")
        if codec == "DXT3":
            return _encode_bc2(rgba, encoded)
        if codec == "DXT1":
            rgba.putalpha(rgba.getchannel("A").point(lambda value: 255 if value >= 128 else 0))
        rgba.save(encoded, format="DDS", pixel_format=codec)
        return encoded.getvalue()[128:]


def decode_level(blocks, width, height, format, temp, encoder):
    if format.is_astc:
        astc, png = temp / "level.astc", temp / "decoded.png"
        astc.write_bytes(_astc_header(width, height, format) + blocks)
        _run_encoder(encoder, "-ds" if format.srgb else "-dl", astc, png, "-silent")
        with Image.open(png) as image:
            return image.copy()
    with BytesIO() as dds:
        # Decode the numeric samples unchanged and label colour space in the PNG.
        stored = {
            Format.BC1_SRGB: Format.BC1_UNORM, Format.BC2_SRGB: Format.BC2_UNORM,
            Format.BC3_SRGB: Format.BC3_UNORM, Format.BC7_SRGB: Format.BC7_UNORM,
        }.get(format, format)
        write_header(dds, width, height, 1, stored, "RGBA")
        dds.write(blocks)
        dds.seek(0)
        with Image.open(dds, formats=["DDS"]) as image:
            return image.copy()


def save_png(pixels, target, format):
    info = PngImagePlugin.PngInfo()
    if format.srgb:
        info.add(b"sRGB", b"\0")
    pixels.save(target, pnginfo=info)


def resize_channel(channel, size, linearize=False):
    if channel.size == size:
        return channel
    if not linearize:
        return channel.resize(size, Image.Resampling.BOX)
    samples = (value / 255 for value in range(256))
    lut = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in samples]
    linear = channel.point(lut, "F").resize(size, Image.Resampling.BOX)
    values = bytes(round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))
                   for v in linear.get_flattened_data())
    return Image.frombytes("L", size, values)


def _png_to_dds(source, target, format, mipmaps, channel_mapping):
    encoder = _encoder() if format.is_astc else None
    remap = channel_mapping != IDENTITY_MAPPING
    with source.open("rb") as file:
        png_header = file.read(25)
        file.seek(0)
        with Image.open(file, formats=["PNG"]) as image:
            width, height = image.size
            keyed_16_bit = png_header[24:25] == b"\x10" and "transparency" in image.info
            if keyed_16_bit and not remap and format.is_astc:
                # Let the ASTC CLI match the full 16-bit transparency key.
                mode = "LA" if image.mode in ("I", "I;16") else "RGBA"
                pixels = None
            else:
                pixels = (_keyed_16_bit_pixels(image, file, "A" in channel_mapping)
                          if keyed_16_bit else _png_pixels(image))
                if remap:
                    pixels = _remap_channels(pixels, channel_mapping)
                mode = pixels.mode
    if format == Format.BC4_UNORM:
        pixels = pixels.convert("RGBA").getchannel("R")
        mode = "L"
    elif format in (Format.BC5_UNORM, Format.RGB8):
        pixels = pixels.convert("RGB")
        mode = "RGB"
    elif format == Format.RGBA8:
        pixels = pixels.convert("RGBA")
        mode = "RGBA"
    if max(width, height) >= 2**24:
        raise ValueError("PNG dimensions exceed the supported limit.")

    count = max(width, height).bit_length() if mipmaps else 1
    with target.open("wb") as output:
        write_header(output, width, height, count, format, mode)
        for w, h, size in mip_sizes(width, height, count, format):
            if pixels is None:
                png, astc = target.with_name("level.png"), target.with_name("level.astc")
                shutil.copyfile(source, png)
                blocks = _encode_astc_png(png, astc, w, h, size, format, encoder)
                if count > 1:
                    pixels = decode_level(blocks, w, h, format, target.parent, encoder).convert(mode)
            else:
                if pixels.size != (w, h):
                    if (format.srgb or format in BC_ALPHA_CODECS or format == Format.RGBA8
                            or (remap and format not in (Format.BC4_UNORM, Format.BC5_UNORM))):
                        rgba = pixels.convert("RGBA")
                        pixels = Image.merge("RGBA", [
                            resize_channel(band, (w, h), format.srgb and channel != "A")
                            for channel, band in zip("RGBA", rgba.split())
                        ])
                    else:
                        pixels = pixels.resize((w, h), Image.Resampling.BOX)
                blocks = encode_level(pixels, format, target.parent, encoder)
            if len(blocks) != size:
                raise RuntimeError("Unexpected compressed texture size.")
            output.write(blocks)


def _dds_to_png(source, target):
    with source.open("rb") as file:
        width, height, count, format, mode, raw_mode, pitch = read_texture_header(file)
        if Image.MAX_IMAGE_PIXELS and width * height > 2 * Image.MAX_IMAGE_PIXELS:
            raise ValueError("DDS dimensions exceed the PNG image size limit.")
        remaining = os.fstat(file.fileno()).st_size - file.tell()
        if raw_mode is not None:
            row_bytes = width * len(raw_mode)
            pitch = pitch or row_bytes
            aligned_pitch = (row_bytes + 3) & ~3
            if pitch not in (row_bytes, aligned_pitch):
                raise ValueError("Unsupported uncompressed DDS row pitch.")
            # Legacy writers may align each row to a DWORD.
            total = 0
            for w, h, _ in mip_sizes(width, height, count, format):
                stride = w * len(raw_mode)
                if pitch != row_bytes:
                    stride = (stride + 3) & ~3
                total += h * stride
            if remaining < total:
                raise ValueError("Truncated DDS texture data.")
            image = Image.frombytes(mode, (width, height), file.read(pitch * height),
                                    "raw", raw_mode, pitch, 1)
            save_png(image, target, format)
            return
        sizes = list(mip_sizes(width, height, count, format))
        if remaining < sum(level[2] for level in sizes):
            raise ValueError("Truncated DDS texture data.")
        blocks = file.read(sizes[0][2])
    image = decode_level(blocks, width, height, format, target.parent,
                         _encoder() if format.is_astc else None)
    save_png(image.convert(mode), target, format)


def _choose_output(destination, confirm_overwrite):
    """Return a destination and overwrite permission, or None on cancellation."""
    while os.path.lexists(destination):
        if destination.is_dir():
            raise IsADirectoryError(f"Filename conflict: a directory is named {destination.name}.")
        if confirm_overwrite is None:
            raise FileExistsError(f"Filename conflict: {destination.name} already exists.")
        choice = confirm_overwrite(destination)
        if choice is True:
            return destination, True
        if not choice:
            return None
        destination = Path(choice)
    return destination, False


def _publish_output(result, destination, overwrite):
    # Stage on the destination filesystem so replacing the output is atomic.
    with NamedTemporaryFile(dir=destination.parent, prefix=".ddswitch-", delete=False) as staged:
        temporary = Path(staged.name)
        try:
            with staged, result.open("rb") as data:
                shutil.copyfileobj(data, staged)
            if not overwrite:
                # A file created during conversion must not be overwritten.
                try:
                    destination.touch(exist_ok=False)
                except FileExistsError as error:
                    raise FileExistsError(
                        f"Filename conflict: {destination.name} appeared during conversion."
                    ) from error
            try:
                temporary.replace(destination)
            except OSError:
                if not overwrite:
                    destination.unlink(missing_ok=True)
                raise
        finally:
            temporary.unlink(missing_ok=True)
    return destination


def convert(source, *, format=Format.ASTC_5X5_UNORM, mipmaps=False,
            channel_mapping=IDENTITY_MAPPING, confirm_overwrite=None):
    """Convert to the chosen output path, returning None when cancelled."""
    source = Path(source)
    extension = source.suffix.lower()
    if extension not in (".png", ".dds"):
        raise ValueError("Expected a PNG or DDS file.")
    destination = source.with_suffix(".dds" if extension == ".png" else ".png")
    output = _choose_output(destination, confirm_overwrite)
    if output is None:
        return None
    with TemporaryDirectory(prefix="ddswitch-") as folder:
        if extension == ".png":
            channel_mapping = tuple(channel_mapping)
            if (len(channel_mapping) != 4
                    or any(channel not in CHANNEL_SOURCES for channel in channel_mapping)):
                raise ValueError("Expected four channel sources from R, G, B, A, 0, or 1.")
            result = Path(folder) / "converted.dds"
            try:
                _png_to_dds(source, result, Format(format), mipmaps, channel_mapping)
            except Image.DecompressionBombError as error:
                raise ValueError("PNG dimensions exceed the image size limit.") from error
        else:
            result = Path(folder) / "converted.png"
            _dds_to_png(source, result)
        return _publish_output(result, *output)
