"""Génère packaging/AutoLogik.ico (logo : échelle de contacts sur fond bleu Windows). Usage : python scripts/make_icon.py"""
from pathlib import Path

from PIL import Image, ImageDraw

BLUE, WHITE = (0, 103, 192, 255), (255, 255, 255, 255)
SEGMENTS = [((6, 11), (12, 11)), ((20, 11), (26, 11)), ((12, 7), (12, 15)), ((20, 7), (20, 15)),
            ((6, 21), (10, 21)), ((22, 21), (26, 21)), ((10, 17), (10, 25)), ((22, 17), (22, 25))]


def draw(size: int) -> Image.Image:
    k = 8  # sur-échantillonnage
    s = size * k
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 8 / 32), fill=BLUE)
    u, w = s / 32, max(2.4 * s / 32, 1)
    for (x1, y1), (x2, y2) in SEGMENTS:
        d.line((x1 * u, y1 * u, x2 * u, y2 * u), fill=WHITE, width=int(w))
        for x, y in ((x1, y1), (x2, y2)):  # bouts arrondis
            d.ellipse((x * u - w / 2, y * u - w / 2, x * u + w / 2, y * u + w / 2), fill=WHITE)
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "packaging" / "AutoLogik.ico"
    draw(256).save(out, format="ICO", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)], append_images=[draw(n) for n in (16, 24, 32, 48, 64, 128)])
    print(out, out.stat().st_size, "octets")
