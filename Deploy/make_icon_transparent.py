"""
Future-proof helper to make near-white pixels transparent in an image.

Usage:
    python Deploy/make_icon_transparent.py

This is useful when you regenerate the icon from a new design (e.g. from Figma or AI).
"""

from PIL import Image
import os
from pathlib import Path

def make_white_transparent(src_path: str | Path, threshold: int = 245, inplace: bool = True):
    """
    Makes pixels that are close to pure white fully transparent.

    Args:
        src_path: Path to the image (PNG recommended for transparency).
        threshold: 0-255. Pixels where R, G, and B are all >= this value become transparent.
        inplace: If True, overwrites the file. If False, returns the modified Image.
    """
    src_path = Path(src_path)
    img = Image.open(src_path).convert("RGBA")
    px = img.load()

    width, height = img.size
    changed = 0

    for y in range(height):
        for x in range(width):
            r, g, b, a = px[x, y]
            if r >= threshold and g >= threshold and b >= threshold:
                px[x, y] = (r, g, b, 0)  # fully transparent
                changed += 1

    if inplace:
        img.save(src_path, "PNG")
        print(f"Updated {src_path} — {changed} pixels made transparent (threshold={threshold})")
        return None
    else:
        print(f"Processed {src_path} — {changed} pixels would be made transparent")
        return img


if __name__ == "__main__":
    # Default behavior: process the standard source file used for this project
    source = Path(__file__).parent / "icon_source.png"

    if source.exists():
        make_white_transparent(source, threshold=245)
    else:
        print(f"Source file not found: {source}")
        print("Please run this script from the Deploy/ folder or adjust the path.")