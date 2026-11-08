"""Prévia (só desenvolvimento): desenha a galeria 3D e a estante com Pillow, usando a MESMA matemática do app
(projection.py, gallery.py, shelf.py). Serve para ver o resultado sem o Qt. Uso: python tools/preview_ui3d.py pasta_saida"""
import sys
from pathlib import Path

sys.path.insert(0, ".")
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from leitor import gallery, palettes, projection as pj, shelf

TITLES = ["Divina Comédia", "Alice no País das Maravilhas", "Justiceiro", "O Tao do Jeet Kune Do",
          "On the Making of Man", "Demolidor", "Dom Casmurro", "Sample HTML", "DOCX Demo"]
HUES = [(120, 60, 160), (200, 170, 90), (170, 30, 30), (50, 90, 130), (40, 130, 70), (150, 20, 20), (90, 90, 90),
        (130, 60, 180), (60, 110, 170)]


def font(size):
    for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_cover(i, w=190, h=285):
    base = HUES[i % len(HUES)]
    img = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(c * (1.0 - 0.45 * k)) for c in base))
    d.rectangle([10, 10, w - 11, h - 11], outline=(255, 255, 255), width=2)
    words, line, lines = TITLES[i % len(TITLES)].split(), "", []
    for wd in words:
        if len(line) + len(wd) > 13 and line:
            lines.append(line); line = wd
        else:
            line = (line + " " + wd).strip()
    lines.append(line)
    for n, text in enumerate(lines):
        d.text((w / 2, h / 2 - 20 + n * 26), text, fill=(255, 255, 255), font=font(20), anchor="mm")
    bar_w = int((w - 20) * (0.1 * (i % 5)))
    d.rectangle([10, h - 18, 10 + bar_w, h - 12], fill=(255, 210, 80))
    return img


def paste_quad(canvas, img, quad, alpha=1.0, shade=1.0):
    """Cola `img` dentro do quadrilátero `quad` (equivale ao QTransform.quadToQuad do app)."""
    if shade < 1:
        img = ImageEnhance.Brightness(img).enhance(shade)
    w, h = img.size
    xs, ys = [p[0] for p in quad], [p[1] for p in quad]
    x0, y0, x1, y1 = int(min(xs)) - 2, int(min(ys)) - 2, int(max(xs)) + 3, int(max(ys)) + 3
    size = (x1 - x0, y1 - y0)
    local = [(x - x0, y - y0) for x, y in quad]
    coeffs = pj.perspective_coeffs(local, [(0, 0), (w, 0), (w, h), (0, h)])
    layer = img.convert("RGBA").transform(size, Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(local, fill=int(255 * alpha))
    layer.putalpha(Image.composite(layer.getchannel("A"), Image.new("L", size, 0), mask).point(lambda v: int(v * alpha)))
    canvas.alpha_composite(layer, (x0, y0))


def gradient(size, top, bottom):
    w, h = size
    img = Image.new("RGB", size)
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bottom)))
    return img


def hexrgb(s):
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


def render_gallery(theme, position, out, size=(1100, 600)):
    pal = gallery.gallery_palette(palettes.resolve(theme))
    W, H = size
    bg = gradient(size, hexrgb(pal["bg_top"]), hexrgb(pal["bg_bottom"])).convert("RGBA")
    floor_y = int(H * 0.72)
    d = ImageDraw.Draw(bg, "RGBA")
    d.rectangle([0, floor_y, W, H], fill=hexrgb(pal["floor"]) + (255,))
    d.line([(0, floor_y), (W, floor_y)], fill=hexrgb(pal["line"]) + (110,), width=1)
    spot = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(spot).ellipse([W / 2 - 260, 20, W / 2 + 260, floor_y + 30], fill=hexrgb(pal["spot"]) + (70,))
    from PIL import ImageFilter
    bg.alpha_composite(spot.filter(ImageFilter.GaussianBlur(70)))
    p = gallery.GalleryParams()
    covers = [make_cover(i) for i in range(len(TITLES))]
    for i in gallery.visible_indices(position, len(covers), p.radius):
        pose = gallery.item_pose(i - position, p)
        cx = W / 2 + pose.x
        cy = floor_y - p.cover_h / 2
        quad = pj.project_quad(cx, cy, p.cover_w, p.cover_h, pose.yaw, p.focal, pose.push)
        # sombra no chão
        x0, _y0, x1, _y1 = pj.quad_bounds(quad)
        sh = Image.new("RGBA", size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([x0, floor_y - 6, x1, floor_y + 14], fill=(0, 0, 0, int(150 * pose.alpha)))
        bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        # reflexo (espelhado, apagando com a distância)
        refl_quad = [(x, 2 * floor_y - y) for x, y in (quad[3], quad[2], quad[1], quad[0])]
        refl = covers[i].transpose(Image.FLIP_TOP_BOTTOM)
        fade = Image.linear_gradient("L").resize(refl.size).rotate(180)
        refl = refl.convert("RGBA")
        refl.putalpha(fade.point(lambda v: int(v * 0.30)))
        paste_quad(bg, refl, [refl_quad[3], refl_quad[2], refl_quad[1], refl_quad[0]][::1], pose.alpha, pose.shade)
        paste_quad(bg, covers[i], quad, pose.alpha, pose.shade)
    ImageDraw.Draw(bg).text((W / 2, floor_y + 70), TITLES[round(position) % len(TITLES)], fill=hexrgb(pal["text"]),
                            font=font(20), anchor="mm")
    bg.convert("RGB").save(out)


def render_shelf(theme, hovered, out, size=(900, 260), t=1.0):
    pal = palettes.resolve(theme)
    W, H = size
    bgc = hexrgb(__import__("leitor.colors", fromlist=["solid"]).solid(pal["card"]))
    img = Image.new("RGBA", size, bgc + (255,))
    d = ImageDraw.Draw(img, "RGBA")
    base_y = H - 46
    left = 190
    keys = [f"{TITLES[i % len(TITLES)]}{i}" for i in range(11)]
    slots, hidden = shelf.layout_books(keys, W - left - 20)
    d.text((24, 40), "Justiceiro", fill=hexrgb(pal["text"]) if pal["text"].startswith("#") else (255, 255, 255), font=font(22))
    # tábua
    d.rectangle([left - 10, base_y, W - 10, base_y + 14], fill=hexrgb(__import__("leitor.colors", fromlist=["solid"]).solid(pal["track"])) + (255,))
    d.rectangle([left - 10, base_y, W - 10, base_y + 2], fill=(255, 255, 255, 60))
    d.rectangle([left - 10, base_y + 14, W - 10, base_y + 22], fill=(0, 0, 0, 50))
    covers = [make_cover(i, 102, 150) for i in range(len(slots))]
    extra = shelf.pulled_geometry(slots[hovered].width, t)[4] if hovered is not None else 0.0
    for slot in slots:
        x = left + slot.x + shelf.neighbor_shift(slot.index, hovered, extra)
        rgb = HUES[slot.index % len(HUES)]
        if slot.index == hovered and t > 0:
            yaw, lift, fwd, off, _e = shelf.pulled_geometry(slot.width, t)
            faces = pj.box_faces(x + slot.width / 2 - (off + slot.width / 2) , base_y - lift, slot.width,
                                 shelf.cover_width(), shelf.BOOK_H, yaw, shelf.FOCAL, fwd)
            sp = ImageDraw.Draw(img)
            if faces["spine"]:
                sp.polygon(faces["spine"], fill=shelf.shade(rgb, 0.8))
            if faces["cover"]:
                paste_quad(img, covers[slot.index], faces["cover"])
        else:
            d.rectangle([x, base_y - shelf.BOOK_H, x + slot.width, base_y], fill=rgb + (255,))
            d.rectangle([x, base_y - shelf.BOOK_H, x + 2, base_y], fill=(255, 255, 255, 30))
            d.rectangle([x + slot.width - 3, base_y - shelf.BOOK_H, x + slot.width, base_y], fill=(0, 0, 0, 60))
            d.rectangle([x + 5, base_y - shelf.BOOK_H + 14, x + slot.width - 5, base_y - shelf.BOOK_H + 16], fill=(255, 255, 255, 90))
    img.convert("RGB").save(out)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "preview")
    out.mkdir(parents=True, exist_ok=True)
    render_gallery("dark", 3.0, out / "gallery_dark.png")
    render_gallery("sepia", 2.4, out / "gallery_sepia_moving.png")
    render_gallery("green", 0.0, out / "gallery_green_start.png")
    render_shelf("dark", 4, out / "shelf_dark.png")
    render_shelf("light", None, out / "shelf_light_idle.png")
    print("ok", sorted(p.name for p in out.iterdir()))
