"""Tạo icon PNG cho PWA (vẽ giống web/icons/icon.svg). Chạy: python scripts/make_icons.py (cần pillow)."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "web" / "icons"
RECTS = [  # (x, y, w, h, r, màu) trên khung 512
    (112, 128, 288, 256, 28, "#fffdf8"),
    (148, 166, 216, 44, 10, "#a8231c"),
    (148, 236, 100, 112, 10, "#e4dccf"),
    (268, 238, 96, 16, 8, "#6d665c"),
    (268, 270, 96, 16, 8, "#6d665c"),
    (268, 302, 96, 16, 8, "#6d665c"),
    (268, 334, 64, 16, 8, "#6d665c"),
]

def draw(size: int) -> Image.Image:
    k = 4  # vẽ to rồi thu nhỏ cho mịn
    S = size * k
    s = S / 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(112 * s), fill="#a8231c")
    for x, y, w, h, r, c in RECTS:
        d.rounded_rectangle([x * s, y * s, (x + w) * s, (y + h) * s], radius=r * s, fill=c)
    return img.resize((size, size), Image.LANCZOS)

for size in (192, 512):
    draw(size).save(OUT / f"icon-{size}.png")
    print("ok", size)
