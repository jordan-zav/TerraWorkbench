"""Keep Kemess PNGs legible within the QGIS package size limit."""

from PIL import Image


def optimize_png(path, max_width=None):
    """Encode a documentation preview with one shared palette for all panels."""
    with Image.open(path) as source:
        image = source.convert("RGB")
    if max_width is not None and image.width > max_width:
        image.thumbnail((max_width, image.height), Image.Resampling.LANCZOS)
    indexed = image.quantize(96, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    indexed.save(path, "PNG", optimize=True)
