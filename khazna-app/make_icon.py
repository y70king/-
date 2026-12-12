"""Draws the launcher icon (a simple safe) into res/mipmap-*/ic_launcher.png."""
import os
import sys

from PIL import Image, ImageDraw

SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def draw(px):
    s = 4  # draw large, then shrink for smooth edges
    n = px * s
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([n * 0.04, n * 0.04, n * 0.96, n * 0.96], radius=n * 0.22, fill="#1E3A5F")
    d.rounded_rectangle([n * 0.2, n * 0.22, n * 0.8, n * 0.78], radius=n * 0.07, fill="#F2C14E")
    d.rounded_rectangle([n * 0.26, n * 0.28, n * 0.74, n * 0.72], radius=n * 0.05, fill="#E0A82E")
    c, r = n * 0.5, n * 0.13
    d.ellipse([c - r, c - r, c + r, c + r], fill="#1E3A5F")
    r2 = n * 0.05
    d.ellipse([c - r2, c - r2, c + r2, c + r2], fill="#F2C14E")
    for dx in (-1, 1):
        x = c + dx * n * 0.3
        d.rectangle([x - n * 0.015, n * 0.34, x + n * 0.015, n * 0.42], fill="#1E3A5F")
        d.rectangle([x - n * 0.015, n * 0.58, x + n * 0.015, n * 0.66], fill="#1E3A5F")
    return img.resize((px, px), Image.LANCZOS)


def main(res_dir):
    for name, px in SIZES.items():
        out = os.path.join(res_dir, f"mipmap-{name}")
        os.makedirs(out, exist_ok=True)
        draw(px).save(os.path.join(out, "ic_launcher.png"))


if __name__ == "__main__":
    main(sys.argv[1])
