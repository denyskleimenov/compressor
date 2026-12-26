"""Local-only Finder compression."""
import argparse
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pikepdf as pdf
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()
def parse_mb(value):
    try:
        limit = int(float(value.strip().replace(",", ".")) * 1_000_000) - 1
        if limit > 0:
            return limit
    except (ValueError, OverflowError):
        pass
    raise ValueError("Enter a positive size in MB.")


def ask_limit():
    prompt = "Maximum size per file in MB"
    while True:
        reply = subprocess.run(["/usr/bin/osascript", "-e",
            'on run argv\nreturn text returned of (display dialog (item 1 of argv) default answer "3" with title "Compress to Size")\nend run',
            "--", prompt], capture_output=True, text=True)
        if reply.returncode:
            if "-128" in reply.stderr:
                sys.exit(0)
            raise RuntimeError(reply.stderr)
        try:
            return parse_mb(reply.stdout)
        except ValueError as error:
            prompt = str(error)


def image_mode(space):
    if isinstance(space, pdf.Array) and len(space) == 2 and space[0] == pdf.Name.ICCBased:
        return {1: "L", 3: "RGB"}.get(space[1].get("/N"))
    return {"/DeviceRGB": "RGB", "/DeviceGray": "L"}.get(str(space))



def encode(image, quality, scale, fmt="JPEG"):
    if scale < 1:
        image = image.resize(tuple(max(1, round(n * scale)) for n in image.size),
                             Image.Resampling.LANCZOS)
    out = io.BytesIO()
    image.save(out, fmt, quality=quality, optimize=True, subsampling=0,
               icc_profile=image.info.get("icc_profile"))
    return out.getvalue(), image.size


def choose(original, lossless, render, limit):
    best = lossless if lossless and len(lossless) < original else None
    if limit is None:
        data = render(92, 1)
        return data if len(data) < (len(best) if best else original) else best
    if best and len(best) <= limit:
        return best
    # Always encode from the source. Keep native resolution as long as possible.
    for scale in (1, .85, .7, .55, .4):
        low, high = 76, 99
        fit = None
        while low <= high:
            quality = (low + high) // 2
            data = render(quality, scale)
            if len(data) < (len(best) if best else original):
                best = data
            if len(data) <= limit and len(data) < original:
                fit = data
                low = quality + 1
            else:
                high = quality - 1
        if fit:
            return fit
    return best


def save_pdf(doc):
    out = io.BytesIO()
    doc.save(out, object_stream_mode=pdf.ObjectStreamMode.generate,
             recompress_flate=True)
    return out.getvalue()


def compress_pdf(path, size, limit):
    with pdf.open(path) as doc:
        if doc.is_encrypted:
            raise ValueError("Protected PDF skipped.")
        images = []
        for obj in doc.objects:
            if isinstance(obj, pdf.Dictionary) and "/ByteRange" in obj:
                raise ValueError("Signed PDF skipped to protect its signature.")
            if not isinstance(obj, pdf.Stream) or obj.get("/Subtype") != pdf.Name.Image:
                continue
            if (not image_mode(obj.get("/ColorSpace"))
                    or obj.get("/BitsPerComponent") != 8
                    or any(k in obj for k in ("/Mask", "/SMask", "/Decode", "/ImageMask", "/Alternates"))
                    or obj.get("/Length", 0) < 32000):
                continue
            images.append(obj.objgen)

        base = save_pdf(doc)
        if not images or (limit and len(base) <= limit and len(base) < size):
            return base if len(base) < size else None

        def render(quality, scale):
            # Reopen to retain every original stream that doesn't benefit.
            with pdf.open(path) as candidate:
                for key in images:
                    obj = candidate.get_object(key)
                    try:
                        image = pdf.PdfImage(obj).as_pil_image()
                        if image.mode != image_mode(obj.ColorSpace):
                            continue
                        data, (w, h) = encode(image, quality, scale)
                    except (ValueError, OSError, NotImplementedError, pdf.PdfError):
                        continue
                    if len(data) < obj.Length:
                        obj.write(data, filter=pdf.Name.DCTDecode)
                        obj.Width, obj.Height = w, h
                return save_pdf(candidate)

        return choose(size, base, render, limit)


def compress_image(path, size, limit):
    with Image.open(path) as src:
        if getattr(src, "n_frames", 1) != 1:
            raise ValueError("Multi-frame image skipped.")
        image = ImageOps.exif_transpose(src)
        if image.mode not in ("L", "RGB", "RGBA", "LA", "P"):
            raise ValueError("Unsupported color format.")
        png = encode(image, 100, 1, "PNG")[0] if src.format == "PNG" else None
        if "A" in image.getbands() or "transparency" in image.info:
            return (png if png and len(png) < size else None), ".png"
        if image.mode == "P":
            image = image.convert("RGB")
        result = choose(size, png, lambda q, s: encode(image, q, s)[0], limit)
        return result, ".png" if result is png else ".jpg"


def compress(path, limit=None):
    size = path.stat().st_size
    ext = path.suffix.lower()
    if ext == ".pdf":
        data = compress_pdf(path, size, limit)
        if data:
            with pdf.open(io.BytesIO(data)) as result, pdf.open(path) as source:
                if len(result.pages) != len(source.pages):
                    raise ValueError("Page count changed. No copy saved.")
    elif ext in (".jpg", ".jpeg", ".png", ".heic", ".heif", ".tiff", ".tif", ".webp"):
        data, ext = compress_image(path, size, limit)
        if data:
            with Image.open(io.BytesIO(data)) as result:
                result.load()
    else:
        raise ValueError("Select a PDF or supported image.")
    if not data:
        raise ValueError("No smaller copy possible at these quality settings.")
    with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        for i in range(1, 10000):
            suffix = "" if i == 1 else f" {i}"
            dest = path.with_name(f"{path.stem} compressed{suffix}{ext}")
            try:
                os.link(temp.name, dest)
                return dest, len(data)
            except FileExistsError:
                continue
    raise ValueError("No free output filename.")


def main(paths, limit, finder):
    warnings = []
    for path in paths:
        try:
            dest, size = compress(path, limit)
            print(f"{dest.name} ({size:,} bytes)")
            if limit and size > limit:
                warnings.append(f"{dest.name} is still {size:,} bytes.")
        except Exception as error:
            warnings.append(f"{path.name} — {error}")
    if warnings:
        message = "\n".join(warnings)
        if finder:
            subprocess.run(["/usr/bin/osascript", "-e", 'on run argv\n display alert "Compress Files" message (item 1 of argv)\nend run', "--", message])
        else:
            print(message, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--finder", action="store_true")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--ask", action="store_true")
    options.add_argument("--mb", type=parse_mb)
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    sys.exit(main(args.paths, ask_limit() if args.ask else args.mb, args.finder))
