"""PNG and ASTC DDS conversion independent of Qt."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from .dds import Format, mip_sizes, read_header, write_header

IDENTITY_MAPPING = tuple("RGBA")
CHANNEL_SOURCES = (*IDENTITY_MAPPING, "0", "1")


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


def _astc_header(width, height):
    # ARM's .astc file header (magic, block dimensions, 24-bit image dimensions).
    return (b"\x13\xab\xa1\x5c\x05\x05\x01"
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


def _png_to_dds(source, target, encoder, format, mipmaps, channel_mapping):
    level_png = target.with_name("level.png")
    level_astc = target.with_name("level.astc")
    profile = "s" if format == Format.ASTC_5X5_UNORM_SRGB else "l"
    remap = channel_mapping != IDENTITY_MAPPING

    with source.open("rb") as file:
        png_header = file.read(25)
        file.seek(0)
        with Image.open(file, formats=["PNG"]) as image:
            width, height = image.size
            # The encoder's PNG loader matches a 16-bit transparency key
            # before reducing its samples to 8 bits.
            keyed_16_bit = png_header[24:25] == b"\x10" and "transparency" in image.info
            if keyed_16_bit and not remap:
                mode = "LA" if image.mode in ("I", "I;16") else "RGBA"
                pixels = None
            else:
                pixels = (_keyed_16_bit_pixels(image, file, "A" in channel_mapping)
                          if keyed_16_bit else _png_pixels(image))
                if remap:
                    pixels = _remap_channels(pixels, channel_mapping)
                mode = pixels.mode
    if max(width, height) >= 2**24:
        raise ValueError("PNG dimensions exceed the ASTC limit.")
    count = max(width, height).bit_length() if mipmaps else 1
    with target.open("wb") as output:
        write_header(output, width, height, count, format, mode)
        for w, h, size in mip_sizes(width, height, count):
            if pixels is None:
                shutil.copyfile(source, level_png)
            else:
                if pixels.size != (w, h):
                    if remap:
                        # Filter mapped channels independently for packed textures.
                        pixels = Image.merge("RGBA", [
                            band.resize((w, h), Image.Resampling.BOX)
                            for band in pixels.split()
                        ])
                    else:
                        pixels = pixels.resize((w, h), Image.Resampling.BOX)
                rgba = pixels.convert("RGBA")
                rgba.info.clear()
                rgba.save(level_png)
            _run_encoder(encoder, f"-c{profile}", level_png, level_astc,
                         "5x5", "-medium", "-silent")
            data = level_astc.read_bytes()
            if len(data) != 16 + size or data[:16] != _astc_header(w, h):
                raise RuntimeError("astcenc returned an unexpected texture.")
            output.write(data[16:])
            if pixels is None and count > 1:
                _run_encoder(encoder, f"-d{profile}", level_astc, level_png, "-silent")
                with Image.open(level_png, formats=["PNG"]) as image:
                    pixels = image.convert(mode)


def _dds_to_png(source, target, encoder):
    astc = target.with_name("level.astc")
    decoded = target.with_name("level.png")
    with source.open("rb") as file:
        width, height, count, format, mode = read_header(file)
        if Image.MAX_IMAGE_PIXELS and width * height > 2 * Image.MAX_IMAGE_PIXELS:
            raise ValueError("DDS dimensions exceed the PNG image size limit.")
        sizes = list(mip_sizes(width, height, count))
        if os.fstat(file.fileno()).st_size - file.tell() < sum(level[2] for level in sizes):
            raise ValueError("Truncated DDS texture data.")
        with astc.open("wb") as output:
            output.write(_astc_header(width, height))
            output.write(file.read(sizes[0][2]))
    profile = "-ds" if format == Format.ASTC_5X5_UNORM_SRGB else "-dl"
    _run_encoder(encoder, profile, astc, decoded, "-silent")
    with Image.open(decoded, formats=["PNG"]) as image:
        image.convert(mode).save(target)


def _save_alongside(source, result):
    number = 0
    while True:
        name = source.stem if number == 0 else f"{source.stem} ({number})"
        destination = source.with_name(name + result.suffix)
        try:
            output = destination.open("xb")
        except FileExistsError:
            number += 1
            continue
        try:
            with output, result.open("rb") as data:
                shutil.copyfileobj(data, output)
        except BaseException:
            destination.unlink()
            raise
        return destination


def convert(source, *, format=Format.ASTC_5X5_UNORM, mipmaps=False,
            channel_mapping=IDENTITY_MAPPING):
    """Convert a PNG or DDS and return the new path beside the source."""
    source = Path(source)
    extension = source.suffix.lower()
    if extension not in (".png", ".dds"):
        raise ValueError("Expected a PNG or DDS file.")
    encoder = _encoder()
    with TemporaryDirectory(prefix="ddswitch-") as folder:
        if extension == ".png":
            channel_mapping = tuple(channel_mapping)
            if (len(channel_mapping) != 4
                    or any(channel not in CHANNEL_SOURCES for channel in channel_mapping)):
                raise ValueError("Expected four channel sources from R, G, B, A, 0, or 1.")
            result = Path(folder) / "converted.dds"
            try:
                _png_to_dds(source, result, encoder, Format(format), mipmaps, channel_mapping)
            except Image.DecompressionBombError as error:
                raise ValueError("PNG dimensions exceed the image size limit.") from error
        else:
            result = Path(folder) / "converted.png"
            _dds_to_png(source, result, encoder)
        return _save_alongside(source, result)
