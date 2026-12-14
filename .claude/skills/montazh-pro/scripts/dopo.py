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


def layers(out, title, price, tag, left, accent):
    os.makedirs(out, exist_ok=True)
    acc = hexrgb(accent)
    light = tuple(int(c + (255 - c) * 0.55) for c in acc)
    # фон: светлый центр, насыщенные края (как в референсе)
    bg = Image.new("RGB", (W, H), acc)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((-200, 150, W + 200, 1500), fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(260))
    bg = Image.composite(Image.new("RGB", (W, H), light), bg, glow)
    d = ImageDraw.Draw(bg)
    # заголовок
    if "|" in title:  # строки заданы вручную: подбираем кегль под самую длинную
        lines = [x.strip().upper() for x in title.split("|")]
        size = 120
        while size > 50 and max(F("Oswald-Bold", size).getlength(x) for x in lines) > 960:
            size -= 2
        f = F("Oswald-Bold", size)
    else:
        size = 88
        while True:
            f = F("Oswald-Bold", size)
            lines = wrap(title.upper(), f, 930)
            if len(lines) <= 3 or size <= 70:
                break
            size -= 4
    lh = int(size * 1.08)
    y = 250 if len(lines) <= 2 else 228
    for ln in lines:
        d.text((W / 2, y), ln, font=f, anchor="ma", fill=(17, 17, 17))
        y += lh
    ty = y + (22 if len(lines) <= 2 else 6)
    # цена: белый стикер с наклоном + тёмный ярлык
    fp = F("Oswald-Bold", 80)
    pw = int(fp.getlength(price) + 56); ph = 112
    st = Image.new("RGBA", (pw + 40, ph + 40), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st)
    sd.rectangle((20, 20, 20 + pw, 20 + ph), fill=(255, 255, 255, 255))
    sd.text((20 + pw / 2, 20 + ph / 2 + 2), price, font=fp, anchor="mm", fill=(17, 17, 17))
    st = st.rotate(2.0, resample=Image.BICUBIC, expand=True)
    sh = st.split()[3].filter(ImageFilter.GaussianBlur(10))
    px = int(W / 2 - st.width / 2 - 40)
    bg.paste((0, 0, 0), (px + 8, ty + 10), sh.point(lambda v: v * 0.25))
    bg.paste(st, (px, ty), st)
    if tag:
        tg = pill(tag, 30, bg=(24, 24, 26), fg=acc).rotate(2.0, resample=Image.BICUBIC, expand=True)
        bg.paste(tg, (px + st.width - 50, ty + st.height - 62), tg)
    # тени карточек
    shadow = Image.new("L", (W, H), 0)
    sdw = ImageDraw.Draw(shadow)
    sdw.rounded_rectangle((R["x"], R["y"] + 14, R["x"] + R["w"], R["y"] + R["h"] + 14), radius=R["r"], fill=110)
    lm = Image.new("L", (L["w"], L["h"]), 0)
    ImageDraw.Draw(lm).rounded_rectangle((0, 0, L["w"] - 1, L["h"] - 1), radius=L["r"], fill=90)
    lm = lm.rotate(-L["a"], resample=Image.BICUBIC, expand=True)
    lx, ly = lpos(lm.size)
    shadow.paste(lm, (lx + 6, ly + 14), lm)
    shadow = shadow.filter(ImageFilter.GaussianBlur(22))
    bg.paste((40, 10, 25), (0, 0), shadow)
    bg.save(os.path.join(out, "bg.png"))
    rmask(R["w"], R["h"], R["r"]).save(os.path.join(out, "maskR.png"))
    rmask(L["w"], L["h"], L["r"]).save(os.path.join(out, "maskL.png"))
    lab = pill(left, 30)
    lab.save(os.path.join(out, "labelL.png"))
    json.dump(dict(title_bottom=ty + st.height), open(os.path.join(out, "meta.json"), "w"))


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
