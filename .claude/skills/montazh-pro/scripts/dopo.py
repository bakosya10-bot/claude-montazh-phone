# -*- coding: utf-8 -*-
"""Формат «до / после»: цветной фон, заголовок, цена, слева «без монтажа» (исходник),
справа большая карточка со смонтированным видео. Использование:
  python dopo.py layers <out_dir> --title "..." --price "4 990 ₸" --tag "мини-курс" --left "Монтажсыз" --accent "#FF4FA3"
  python dopo.py build <исходник> <смонтированное.mp4> <out.mp4> <layers_dir>
"""
import os, sys, json, math, subprocess, argparse
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "fonts")
# геометрия карточек
R = dict(x=396, y=626, w=584, h=1038, r=36)          # «после»
L = dict(x=20, y=760, w=420, h=747, r=30, a=-4.0)   # «до», наклон в градусах


def F(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name + ".ttf"), size)


def hexrgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rmask(w, h, r):
    m = Image.new("L", (w * 4, h * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), radius=r * 4, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def pill(text, size=30, bg=(24, 24, 26), fg=(255, 255, 255)):
    f = F("Montserrat-Bold", size)
    w = int(f.getlength(text) + size * 1.4); h = int(size * 1.9)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=12, fill=bg + (240,))
    d.text((w / 2, h / 2), text, font=f, anchor="mm", fill=fg)
    return im


def wrap(text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    return lines


def asterisk(d, cx, cy, r, col, w=None):
    w = w or max(6, int(r * 0.34))
    for k in range(3):
        a = math.pi / 2 + k * math.pi / 3
        dx, dy = math.cos(a) * r, math.sin(a) * r
        d.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=col, width=w)
        for ex, ey in ((cx - dx, cy - dy), (cx + dx, cy + dy)):
            d.ellipse((ex - w / 2, ey - w / 2, ex + w / 2, ey + w / 2), fill=col)


def dashed_rrect(d, box, r, col, w=4, dash=18, gap=12):
    x0, y0, x1, y1 = box
    pts = []
    # периметр скруглённого прямоугольника точками
    def arc(cx, cy, a0, a1):
        for i in range(24):
            a = math.radians(a0 + (a1 - a0) * i / 23)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    arc(x1 - r, y0 + r, -90, 0); arc(x1 - r, y1 - r, 0, 90); arc(x0 + r, y1 - r, 90, 180); arc(x0 + r, y0 + r, 180, 270)
    pts.append(pts[0])
    dense = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(bx - ax, by - ay) / 2))
        dense += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n)]
    run, on, seg = 0.0, True, [dense[0]]
    for a, b in zip(dense, dense[1:]):
        run += math.hypot(b[0] - a[0], b[1] - a[1])
        if on:
            seg.append(b)
        if run >= (dash if on else gap):
            if on and len(seg) > 1:
                d.line(seg, fill=col, width=w)
            on, run, seg = not on, 0.0, [b]


def title_line(d, y, text, size, pink):
    """строка заголовка: обычные слова Oswald чёрным, *слово* — розовым рукописным Courgette"""
    parts = []
    for i, chunk in enumerate(text.split("*")):
        if not chunk.strip():
            continue
        script = i % 2 == 1
        parts.append((chunk.strip() if script else chunk.strip().upper(), script))
    fn = F("Oswald-Bold", size); fs = F("Courgette", int(size * 1.05))
    sp = fn.getlength(" ")
    widths = [(fs if sc else fn).getlength(t) for t, sc in parts]
    x = W / 2 - (sum(widths) + sp * (len(parts) - 1)) / 2
    base = y + size * 0.86
    for (t, sc), w in zip(parts, widths):
        if sc:
            d.text((x, base + size * 0.04), t, font=fs, anchor="ls", fill=pink)
        else:
            d.text((x, base), t, font=fn, anchor="ls", fill=(17, 17, 20))
        x += w + sp


def line_width(text, size):
    fn = F("Oswald-Bold", size); fs = F("Courgette", int(size * 1.05))
    parts = [(c.strip(), i % 2 == 1) for i, c in enumerate(text.split("*")) if c.strip()]
    return sum((fs if sc else fn).getlength(t if sc else t.upper()) for t, sc in parts) + fn.getlength(" ") * (len(parts) - 1)


def layers(out, title, price, tag, left, accent):
    os.makedirs(out, exist_ok=True)
    pink = hexrgb(accent)
    # фон как на сайте: светло-серый + белая сетка
    bg = Image.new("RGB", (W, H), (236, 236, 239))
    d = ImageDraw.Draw(bg)
    step = 150
    for x in range(-2, W, step):
        d.rectangle((x, 0, x + 4, H), fill=(255, 255, 255))
    for y in range(-2, H, step):
        d.rectangle((0, y, W, y + 4), fill=(255, 255, 255))
    # заголовок (строки через |)
    lines = [x.strip() for x in title.split("|")]
    size = 112
    while size > 50 and max(line_width(x, size) for x in lines) > 900:
        size -= 2
    lh = int(size * 1.12)
    y0 = 262
    th = lh * len(lines)
    dashed_rrect(d, (54, y0 - 30, W - 54, y0 + th + 18), 46, pink, w=4)
    y = y0
    for ln in lines:
        title_line(d, y, ln, size, pink)
        y += lh
    # звёздочки как на сайте
    asterisk(d, 40, 40, 70, pink)
    asterisk(d, W - 70, y0 - 40, 36, pink)
    asterisk(d, W - 40, H - 120, 60, pink)
    ty = y + 40
    # цена: розовая кнопка-пилюля как «Курсқа жазылу — 4 990 ₸»
    fp = F("Montserrat-Black", 64)
    pw = int(fp.getlength(price) + 90); ph = 110
    px = int(W / 2 - pw / 2)
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle((px, ty + 12, px + pw, ty + ph + 12), radius=ph // 2, fill=120)
    bg.paste(pink, (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
    btn = Image.new("RGB", (pw, ph), pink)
    gd = ImageDraw.Draw(btn)
    p2 = tuple(min(255, int(c + (255 - c) * 0.35)) for c in pink)
    for i in range(pw):
        k = i / pw
        gd.line((i, 0, i, ph), fill=tuple(int(a + (b - a) * k) for a, b in zip(pink, p2)))
    gd.text((pw / 2, ph / 2 + 2), price, font=fp, anchor="mm", fill=(255, 255, 255))
    bg.paste(btn, (px, ty), rmask(pw, ph, ph // 2))
    if tag:
        tg = pill(tag, 28, bg=(17, 17, 20), fg=(255, 255, 255)).rotate(4, resample=Image.BICUBIC, expand=True)
        bg.paste(tg, (px + pw - 34, ty - tg.height + 30), tg)
    # тени карточек
    shadow = Image.new("L", (W, H), 0)
    sdw = ImageDraw.Draw(shadow)
    sdw.rounded_rectangle((R["x"], R["y"] + 14, R["x"] + R["w"], R["y"] + R["h"] + 14), radius=R["r"], fill=90)
    lm = Image.new("L", (L["w"], L["h"]), 0)
    ImageDraw.Draw(lm).rounded_rectangle((0, 0, L["w"] - 1, L["h"] - 1), radius=L["r"], fill=70)
    lm = lm.rotate(-L["a"], resample=Image.BICUBIC, expand=True)
    lx, ly = lpos(lm.size)
    shadow.paste(lm, (lx + 6, ly + 14), lm)
    shadow = shadow.filter(ImageFilter.GaussianBlur(22))
    bg.paste((60, 40, 60), (0, 0), shadow)
    bg.save(os.path.join(out, "bg.png"))
    rmask(R["w"], R["h"], R["r"]).save(os.path.join(out, "maskR.png"))
    rmask(L["w"], L["h"], L["r"]).save(os.path.join(out, "maskL.png"))
    pill(left, 30).save(os.path.join(out, "labelL.png"))
    json.dump(dict(title_bottom=ty + ph), open(os.path.join(out, "meta.json"), "w"))


def lpos(size):
    """левый верхний угол повёрнутой левой карточки (центр — на месте неповёрнутой)"""
    cx, cy = L["x"] + L["w"] / 2, L["y"] + L["h"] / 2
    return int(cx - size[0] / 2), int(cy - size[1] / 2)


def compose_still(lay, raw_rgb, edit_rgb):
    """эскиз: один кадр (PIL RGB 1080x1920 каждый)"""
    bg = Image.open(os.path.join(lay, "bg.png")).convert("RGBA")
    lc = raw_rgb.resize((L["w"], L["h"]), Image.LANCZOS).convert("RGBA")
    from PIL import ImageEnhance
    lc = ImageEnhance.Color(lc).enhance(0.85)
    lab = Image.open(os.path.join(lay, "labelL.png"))
    lc.paste(lab, (int(L["w"] / 2 - lab.width / 2), 34), lab)
    lc.putalpha(Image.open(os.path.join(lay, "maskL.png")))
    lc = lc.rotate(-L["a"], resample=Image.BICUBIC, expand=True)
    bg.alpha_composite(lc, lpos(lc.size))
    rc = edit_rgb.resize((R["w"], R["h"]), Image.LANCZOS).convert("RGBA")
    rc.putalpha(Image.open(os.path.join(lay, "maskR.png")))
    bg.alpha_composite(rc, (R["x"], R["y"]))
    return bg.convert("RGB")


def build(raw, edited, out, lay):
    a = math.radians(L["a"])
    rw = int(abs(L["w"] * math.cos(a)) + abs(L["h"] * math.sin(a))) + 2
    rh = int(abs(L["w"] * math.sin(a)) + abs(L["h"] * math.cos(a))) + 2
    lx, ly = lpos((rw, rh))
    lab = Image.open(os.path.join(lay, "labelL.png"))
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", edited]).strip())
    fc = (
        "[1:v]scale=%d:%d,eq=saturation=0.85,format=rgba[l0];"
        "[l0][4:v]overlay=%d:34[l1];"
        "[2:v]format=gray,scale=%d:%d[ml];[l1][ml]alphamerge[l2];"
        "[l2]rotate=%f:c=none:ow=%d:oh=%d[l3];"
        "[3:v]scale=%d:%d,format=rgba[r0];[5:v]format=gray,scale=%d:%d[mr];[r0][mr]alphamerge[r1];"
        "[0:v][l3]overlay=%d:%d:shortest=1[b1];[b1][r1]overlay=%d:%d:shortest=1,format=yuv420p[v]"
    ) % (L["w"], L["h"], int(L["w"] / 2 - lab.width / 2), L["w"], L["h"], a, rw, rh,
         R["w"], R["h"], R["w"], R["h"], lx, ly, R["x"], R["y"])
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-loop", "1", "-framerate", "30", "-t", "%.3f" % dur, "-i", os.path.join(lay, "bg.png"),
           "-i", raw, "-loop", "1", "-i", os.path.join(lay, "maskL.png"), "-i", edited,
           "-loop", "1", "-i", os.path.join(lay, "labelL.png"), "-loop", "1", "-i", os.path.join(lay, "maskR.png"),
           "-filter_complex", fc, "-map", "[v]", "-map", "3:a", "-r", "30", "-t", "%.3f" % dur,
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "copy", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print("ГОТОВО:", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("args", nargs="*")
    ap.add_argument("--title"); ap.add_argument("--price"); ap.add_argument("--tag", default="")
    ap.add_argument("--left", default="Монтажсыз"); ap.add_argument("--accent", default="#FF4FA3")
    a = ap.parse_args()
    if a.cmd == "layers":
        layers(a.args[0], a.title, a.price, a.tag, a.left, a.accent)
    else:
        build(*a.args)
