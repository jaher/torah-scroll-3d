"""Generate high-resolution bespoke textures for torah-scroll-3d:
1. Rich longitudinal walnut hardwood grain (walnut_wood.jpg) for Bimah & Atzei Chayim
2. Royal crimson velvet Torah Mantle embroidery (mantle_albedo/metal/rough.jpg) with clean Luchot,
   Baroque embroidered crown, laurel vine scrollwork, and כתר תורה
3. Silver Breastplate textures: engraved Ten Commandments (tass_luchot.jpg), framed שבת parsha
   plaque (tass_plaque.jpg), and stippled/hammered antique repousse silver (tass_repousse.jpg)
"""
import math
import os
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT_DIR = "/workspace/assets/textures"
FONT_PATH = "/workspace/assets/fonts/StamAshkenazCLM.ttf"


def draw_rtl_text(draw, text, xy, font, fill, anchor="mm"):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x, y = xy
    if anchor == "mm":
        x -= tw / 2
        y -= th / 2
    draw.text((x, y), text, font=font, fill=fill)


def make_walnut_wood_texture():
    """Seamless 1024x1024 rich dark European walnut wood grain with cathedral arches & fine pores."""
    os.makedirs(OUT_DIR, exist_ok=True)
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H))
    px = img.load()
    rng = random.Random(101)

    # Precompute smooth 1D noise tables for fast organic cathedral wood rings
    col_off = [math.sin(x * 0.018) * 1.8 + math.sin(x * 0.043 + 1.2) * 0.9 for x in range(W)]
    for y in range(H):
        yv = y / H
        for x in range(W):
            xv = x / W
            # Cathedral grain + fine longitudinal streaks
            ring_coord = (xv * 14.0 + col_off[x] * 0.45 + 0.55 * math.sin(yv * math.pi * 2.0 + xv * 6.0))
            ring = 0.5 + 0.5 * math.sin(ring_coord * math.pi * 2.0)
            ring = ring ** 1.65
            fine = 0.5 + 0.5 * math.sin(xv * 170.0 + math.sin(yv * 12.0) * 2.2)
            pore = -14 if (rng.random() < 0.015 and fine < 0.35) else 0
            # Deep warm walnut brown palette (dark heartwood to warm amber-umber streaks)
            t = 0.72 * ring + 0.28 * fine
            r = int(max(18, min(255, 42 + t * 54 + pore)))
            g = int(max(10, min(255, 20 + t * 29 + pore * 0.6)))
            b = int(max(6,  min(255, 10 + t * 14 + pore * 0.4)))
            px[x, y] = (r, g, b)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.45))
    img.save(os.path.join(OUT_DIR, "walnut_wood.jpg"), quality=92)
    print("Generated walnut_wood.jpg")


def make_mantle_textures():
    """Upgraded 1024x1024 velvet mantle albedo + metal + roughness:
    clean seamless cream satin Luchot with crisp א-ה / ו-י, ornate arched gold bullion crown,
    graceful embroidered floral vines, Star of David, and כתר תורה."""
    os.makedirs(OUT_DIR, exist_ok=True)
    W, H = 1024, 1024
    base = Image.new("RGB", (W, H), (54, 7, 13))
    metal = Image.new("L", (W, H), 0)
    rough = Image.new("L", (W, H), 232)

    rng = random.Random(42)
    px = base.load()
    for y in range(H):
        row_v = int(4 * math.sin(y * 0.07))
        for x in range(W):
            n = rng.randint(-5, 5) + row_v
            px[x, y] = (
                max(18, min(255, 56 + n)),
                max(3,  min(255, 8 + n // 3)),
                max(6,  min(255, 14 + n // 2)),
            )

    draw_c = ImageDraw.Draw(base)
    draw_m = ImageDraw.Draw(metal)
    draw_r = ImageDraw.Draw(rough)

    GOLD_HI = (238, 198, 88)
    GOLD_MID = (196, 150, 48)
    GOLD_DK = (128, 90, 22)
    CREAM = (238, 226, 198)
    VELVET_DEEP = (68, 8, 15)

    # Top and bottom ornamental gold bullion galloon borders
    for y0, y1 in [(32, 72), (H - 114, H - 64)]:
        draw_c.rectangle([0, y0, W, y1], fill=GOLD_MID)
        draw_m.rectangle([0, y0, W, y1], fill=225)
        draw_r.rectangle([0, y0, W, y1], fill=82)
        draw_c.rectangle([0, y0 + 7, W, y0 + 12], fill=GOLD_DK)
        draw_c.rectangle([0, y1 - 12, W, y1 - 7], fill=GOLD_DK)
        for x in range(16, W, 32):
            ym = (y0 + y1) // 2
            poly = [(x, ym - 10), (x + 12, ym), (x, ym + 10), (x - 12, ym)]
            draw_c.polygon(poly, fill=GOLD_HI, outline=GOLD_DK)
            draw_m.polygon(poly, fill=245)

    # Lush gold bullion fringe threads along bottom hem
    for x in range(3, W, 7):
        col = GOLD_HI if (x // 7) % 2 == 0 else GOLD_MID
        draw_c.line([(x, H - 64), (x, H - 2)], fill=col, width=4)
        draw_m.line([(x, H - 64), (x, H - 2)], fill=235, width=4)
        draw_r.line([(x, H - 64), (x, H - 2)], fill=78, width=4)

    cx = W // 2
    # Double arched gold bullion frame
    draw_c.rounded_rectangle([cx - 214, 130, cx + 214, 825], radius=48, outline=GOLD_HI, width=10)
    draw_c.rounded_rectangle([cx - 196, 148, cx + 196, 807], radius=38, outline=GOLD_MID, width=4)
    draw_m.rounded_rectangle([cx - 214, 130, cx + 214, 825], radius=48, outline=242, width=12)
    draw_r.rounded_rectangle([cx - 214, 130, cx + 214, 825], radius=48, outline=72, width=12)

    # Ornate Baroque Embroidered Crown (domed crimson velvet cap framed by arched gold ribs & jewels!)
    # Velvet dome inside crown
    draw_c.pieslice([cx - 102, 185, cx + 102, 325], 180, 360, fill=VELVET_DEEP, outline=GOLD_HI, width=6)
    # 5 arched gold bullion ribs converging to royal orb at top (cx, 178)
    for rx in (-95, -52, 0, 52, 95):
        pts = []
        for s in range(13):
            t = s / 12.0
            px_r = cx + rx * (1.0 - t) * (1.0 + 0.22 * math.sin(t * math.pi))
            py_r = 285 - 105 * t - 12 * math.sin(t * math.pi)
            pts.append((px_r, py_r))
        draw_c.line(pts, fill=GOLD_HI, width=8)
        draw_m.line(pts, fill=245, width=8)
        draw_r.line(pts, fill=70, width=8)
    # Crown base circlet band with jeweled cabochons
    draw_c.rounded_rectangle([cx - 108, 278, cx + 108, 312], radius=8, fill=GOLD_MID, outline=GOLD_HI, width=4)
    draw_m.rounded_rectangle([cx - 108, 278, cx + 108, 312], radius=8, fill=240, width=4)
    for jx in (-76, -38, 0, 38, 76):
        draw_c.ellipse([cx + jx - 8, 287, cx + jx + 8, 303], fill=GOLD_HI, outline=GOLD_DK, width=2)
    # Royal finial orb at summit
    draw_c.ellipse([cx - 14, 160, cx + 14, 188], fill=GOLD_HI, outline=GOLD_DK, width=3)
    draw_m.ellipse([cx - 14, 160, cx + 14, 188], fill=250)

    # Clean, Seamless Cream Satin Tablets of the Law (Luchot) — NO horizontal cut line!
    for side in (-1, 1):
        lx0 = cx + side * 8 - (96 if side < 0 else 0)
        lx1 = lx0 + 88
        # Fill full tablet interior cleanly first (arch + lower rectangle, zero internal stroke!)
        draw_c.ellipse([lx0, 354, lx1, 434], fill=CREAM)
        draw_c.rectangle([lx0, 394, lx1, 540], fill=CREAM)
        # Outer gold bullion border ONLY along exterior silhouette
        draw_c.arc([lx0, 354, lx1, 434], 180, 360, fill=GOLD_HI, width=7)
        draw_c.line([(lx0, 394), (lx0, 540), (lx1, 540), (lx1, 394)], fill=GOLD_HI, width=7)
        draw_m.arc([lx0, 354, lx1, 434], 180, 360, fill=242, width=8)
        draw_m.line([(lx0, 394), (lx0, 540), (lx1, 540), (lx1, 394)], fill=242, width=8)
        draw_r.rectangle([lx0, 354, lx1, 540], fill=150)

    # Crisp dark-gold embroidered Commandments numerals (א-ה right tablet, ו-י left tablet)
    f_tab = ImageFont.truetype(FONT_PATH, 31)
    right_letters = ["א", "ב", "ג", "ד", "ה"]
    left_letters = ["ו", "ז", "ח", "ט", "י"]
    for idx in range(5):
        ty = 390 + idx * 31
        draw_rtl_text(draw_c, right_letters[idx], (cx + 52, ty), f_tab, GOLD_DK)
        draw_rtl_text(draw_c, left_letters[idx], (cx - 52, ty), f_tab, GOLD_DK)

    # Embroidered Hebrew title "כתר תורה" cleanly centered below Luchot
    f_big = ImageFont.truetype(FONT_PATH, 60)
    draw_rtl_text(draw_c, "כתר תורה", (cx, 620), f_big, GOLD_HI)
    draw_rtl_text(draw_m, "כתר תורה", (cx, 620), f_big, 245)
    draw_rtl_text(draw_r, "כתר תורה", (cx, 620), f_big, 70)

    # Star of David (Magen David)
    r_star = 44
    cy_star = 728
    tri1 = [(cx + r_star * math.cos(math.radians(-90 + 120 * k)), cy_star + r_star * math.sin(math.radians(-90 + 120 * k))) for k in range(3)]
    tri2 = [(cx + r_star * math.cos(math.radians(90 + 120 * k)), cy_star + r_star * math.sin(math.radians(90 + 120 * k))) for k in range(3)]
    draw_c.polygon(tri1, outline=GOLD_HI, width=6)
    draw_c.polygon(tri2, outline=GOLD_HI, width=6)
    draw_m.polygon(tri1, outline=245, width=7)
    draw_m.polygon(tri2, outline=245, width=7)

    # Graceful embroidered golden laurel/olive vine branches curving symmetrically around the Star of David
    for sx in (-1, 1):
        stem = []
        for s in range(21):
            t = s / 20.0
            vx = cx + sx * (72 + 102 * t)
            vy = 768 - 52 * math.sin(t * math.pi * 0.85) - 18 * t
            stem.append((vx, vy))
        draw_c.line(stem, fill=GOLD_MID, width=5)
        draw_m.line(stem, fill=235, width=5)
        draw_r.line(stem, fill=76, width=5)

        # Delicate pointed laurel leaves alternating along each vine stem
        for s in range(3, 19, 3):
            x0, y0 = stem[s]
            x1, y1 = stem[min(20, s + 1)]
            ang = math.atan2(y1 - y0, x1 - x0)
            for leaf_side in (-1, 1):
                la = ang + leaf_side * 0.85
                lx = x0 + math.cos(la) * 20
                ly = y0 + math.sin(la) * 20
                mx = x0 + math.cos(la + leaf_side * 0.25) * 11
                my = y0 + math.sin(la + leaf_side * 0.25) * 11
                nx = x0 + math.cos(la - leaf_side * 0.25) * 11
                ny = y0 + math.sin(la - leaf_side * 0.25) * 11
                leaf = [(x0, y0), (mx, my), (lx, ly), (nx, ny)]
                draw_c.polygon(leaf, fill=GOLD_HI, outline=GOLD_DK)
                draw_m.polygon(leaf, fill=245)
                draw_r.polygon(leaf, fill=74)

    base.save(os.path.join(OUT_DIR, "mantle_albedo.jpg"), quality=92)
    metal.save(os.path.join(OUT_DIR, "mantle_metal.jpg"), quality=90)
    rough.save(os.path.join(OUT_DIR, "mantle_rough.jpg"), quality=90)
    print("Generated upgraded mantle embroidery textures")


def make_tass_textures():
    """Generate 3 silver breastplate textures:
    1. tass_luchot.jpg (Ten Commandments engraved silver tablets)
    2. tass_plaque.jpg (framed antique silver/gold festival plaque inscribed 'שבת')
    3. tass_repousse.jpg (stippled/hammered antique repousse silver with oxidized floral patina)
    """
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Luchot (Ten Commandments)
    W, H = 512, 512
    img = Image.new("RGB", (W, H), (218, 214, 206))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        v = int(206 + 18 * math.sin(y / H * math.pi))
        draw.line([(0, y), (W, y)], fill=(v, v - 2, v - 6))
    draw.rectangle([14, 14, W - 14, H - 14], outline=(78, 74, 70), width=9)
    draw.rectangle([28, 28, W - 28, H - 28], outline=(142, 138, 132), width=3)
    draw.line([(W // 2, 14), (W // 2, H - 14)], fill=(64, 60, 56), width=11)

    f = ImageFont.truetype(FONT_PATH, 38)
    right_lines = ["אנכי ה", "לא יהיה", "לא תשא", "זכור את", "כבד את"]
    left_lines = ["לא תרצח", "לא תנאף", "לא תגנב", "לא תענה", "לא תחמד"]
    for i in range(5):
        y = 92 + i * 82
        draw_rtl_text(draw, right_lines[i], (W * 3 // 4 - 4, y), f, (38, 34, 30))
        draw_rtl_text(draw, left_lines[i], (W // 4 + 4, y), f, (38, 34, 30))
    img.save(os.path.join(OUT_DIR, "tass_luchot.jpg"), quality=92)

    # 2. Festival Plaque inscribed "שבת" (Shabbat) with chased gold-gilt border
    PW, PH = 512, 192
    pimg = Image.new("RGB", (PW, PH), (214, 178, 86))
    pdraw = ImageDraw.Draw(pimg)
    pdraw.rectangle([8, 8, PW - 8, PH - 8], outline=(112, 82, 24), width=10)
    pdraw.rectangle([24, 24, PW - 24, PH - 24], fill=(228, 222, 208), outline=(146, 112, 38), width=5)
    f_shab = ImageFont.truetype(FONT_PATH, 88)
    draw_rtl_text(pdraw, "שבת", (PW // 2, PH // 2 + 4), f_shab, (42, 34, 24))
    pimg.save(os.path.join(OUT_DIR, "tass_plaque.jpg"), quality=92)

    # 3. Stippled/Hammered Antique Repousse Silver Backplate with Oxidized Scrollwork
    RW, RH = 512, 512
    rimg = Image.new("RGB", (RW, RH), (154, 150, 144))
    rdraw = ImageDraw.Draw(rimg)
    rng = random.Random(77)
    # Hammered peened background stipple
    for _ in range(3800):
        x = rng.randint(0, RW - 1)
        y = rng.randint(0, RH - 1)
        r = rng.randint(2, 5)
        shade = rng.randint(105, 198)
        rdraw.ellipse([x - r, y - r, x + r, y + r], fill=(shade, shade - 2, shade - 5))
    # Darker oxidized vignette near outer filigree rim & inner center recesses
    for rad in range(250, 150, -4):
        t = (250 - rad) / 100.0
        col = int(92 + t * 65)
        rdraw.ellipse([RW // 2 - rad, RH // 2 - rad, RW // 2 + rad, RH // 2 + rad], outline=(col, col - 2, col - 4), width=3)
    # Bright chased symmetrical floral scrollwork highlights
    for sx in (-1, 1):
        for cy_s in (110, 210, 320, 405):
            bx = RW // 2 + sx * 172
            rdraw.arc([bx - 36, cy_s - 34, bx + 36, cy_s + 34], 0, 290, fill=(226, 224, 218), width=7)
            rdraw.arc([bx - 26, cy_s - 24, bx + 26, cy_s + 24], 40, 320, fill=(84, 80, 76), width=4)
    rimg = rimg.filter(ImageFilter.GaussianBlur(radius=0.6))
    rimg.save(os.path.join(OUT_DIR, "tass_repousse.jpg"), quality=92)
    print("Generated tass_luchot.jpg, tass_plaque.jpg, tass_repousse.jpg")


if __name__ == "__main__":
    make_walnut_wood_texture()
    make_mantle_textures()
    make_tass_textures()
