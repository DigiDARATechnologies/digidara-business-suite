"""Decode and re-encode photos; never return uploaded source bytes."""
import io
import os
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000
FORMATS = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}


def normalize_image(stream, filename):
    extension = os.path.splitext(filename)[1].lower().lstrip('.')
    if extension not in FORMATS:
        raise ValueError("Use a JPEG, PNG or WebP image")
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise OverflowError("Image exceeds 5 MB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format != FORMATS[extension] or source.width * source.height > MAX_PIXELS:
                    raise ValueError("Invalid image format or dimensions")
                source.load()
                image = ImageOps.exif_transpose(source).convert('RGB')
                image.thumbnail((2048, 2048))
                # Copy pixels to discard EXIF, ICC, comments and other source metadata.
                clean = Image.new('RGB', image.size)
                clean.paste(image)
                result = io.BytesIO()
                clean.save(result, format='JPEG', quality=90)
                return result.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError("Invalid image content") from error
