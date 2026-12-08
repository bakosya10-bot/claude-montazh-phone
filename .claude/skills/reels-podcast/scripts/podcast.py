#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reels-podcast — монтаж Reels в стиле «подкаст» (говорящая голова у микрофона).

Стиль по референсу reference/podcast_ref.mp4:
  • паузы вырезаны встык, на склейках смена крупности 100% ↔ 115% (лицо в центре)
  • заголовок-хук собирается по словам под голос: кремовый Oswald + акцент красным рукописным
  • субтитры по одному слову, белые PT Sans Bold с мягкой тенью, на 69% высоты
  • номера пунктов «1/2/3» крупной кремовой цифрой у головы
  • B-roll на весь экран, музыка-подложка с приглушением под голос
  • тёмная кино-цветокоррекция, студийный звук −14 LUFS

Подготовка (движок montazh-pro): probe → analyze → words (см. SKILL.md).
Команды (из корня проекта):
  plan     <видео> [--title "3 бизнеса которые *взлетят* в 2027"] [--keep]
  sketches <видео>                 — 8 кадров → Эскизы/<имя>_podcast_эскизы.jpg
  render   <видео> [--max-mb 90]   — Готовые/<имя>_podcast_vN.mp4
  cover    <видео> --t СЕК --title "…*акцент*…"
  fonts-test "текст"               — проверить, что шрифты рисуют все буквы
"""
import argparse
import difflib
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(SKILL, "fonts")
W, H, FPS = 1080, 1920, 30
SAFE_L, SAFE_T, SAFE_R, SAFE_B = 70, 220, 1010, 1560
CREAM = (243, 237, 181)
RED = (214, 24, 40)
WHITE = (255, 255, 255)
F_TITLE = "Oswald-SemiBold"
F_NUM = "Oswald-Bold"
F_SCRIPT = "KZCarolina-Regular"
F_SUB = "PTSans-Bold"
EMOJI_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/notocoloremoji/NotoColorEmoji-Regular.ttf"
EMOJI_SYS = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"   # apt-get install fonts-noto-color-emoji

DEFAULTS = dict(
    cut=True, pause=0.25, pad_in=0.06, pad_out=0.12,
    zoom_in=1.15, grade="cinema", studio=True,
    sub_y=0.69, sub_size=54, title_y=0.66, title=None, title_min=3.0,
    points=[], broll=[], emoji=[], music=None, sms=None,
)
# sms: {"text": "…", "from": "Хабарлама", "when": "қазір", "s": 0.0, "dur": 3.0,
#       "color": [110, 16, 34], "y": 0.15}  — уведомление «как пришло сообщение» вместо заголовка
SMS_COLOR = (110, 16, 34)        # бордовый

GRADES = {
    # тёмная кинематографика как в референсе: мягкая S-кривая, бирюзовые тени, тёплые света
    "cinema": ("eq=contrast=1.06:saturation=0.90:gamma=0.97,"
               "colorbalance=rs=-0.03:bs=0.04:rh=0.04:gh=0.01:bh=-0.03,"
               "curves=all='0/0.02 0.25/0.215 0.5/0.5 0.75/0.79 1/0.98',"
               "vignette=angle=PI/5"),
    "none": None,
}

# студийная цепочка голоса (до нормализации громкости)
VOICE_CHAIN = ("highpass=f=80,afftdn=nf=-28:nr=10:tn=1,"
               "equalizer=f=250:t=q:w=1.0:g=-2.5,equalizer=f=3500:t=q:w=1.2:g=2.5,"
               "highshelf=f=9000:g=1.5,deesser=i=0.35,"
               "acompressor=threshold=-21dB:ratio=3:attack=8:release=120:makeup=3")


# ================================================================ утилиты
def die(msg):
    print("ОШИБКА: " + msg)
    sys.exit(1)


def run(cmd, quiet=True):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0:
        die("команда упала: %s\n%s" % (" ".join(cmd[:8]), (p.stderr or "")[-3000:]))
    return p


def jload(path, what):
    if not os.path.isfile(path):
        die("нет %s — сначала запусти предыдущий шаг (см. SKILL.md)" % what)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def jsave(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def project(video):
    if not os.path.isfile(video):
        die("нет файла: %s" % video)
    root = os.getcwd()
    name = os.path.splitext(os.path.basename(video))[0]
    work = os.path.join(root, ".montazh", name)
    for d in (work, os.path.join(root, "Эскизы"), os.path.join(root, "Готовые")):
        os.makedirs(d, exist_ok=True)
    return dict(root=root, name=name, work=work, src=os.path.abspath(video),
                edit=os.path.join(work, "podcast.json"))


def next_version(folder, stem, ext):
    n = 0
    for p in glob.glob(os.path.join(folder, glob.escape(stem) + "_v*" + ext)):
        m = re.search(r"_v(\d+)" + re.escape(ext) + "$", p)
        if m:
            n = max(n, int(m.group(1)))
    return os.path.join(folder, "%s_v%d%s" % (stem, n + 1, ext))


def norm(w):
    return re.sub(r"[^\w]", "", w.lower())


def clean(w):
    return re.sub(r"[.,;:!?…«»\"]+", "", w).strip() or w.strip()


_FC = {}


def font(name, size):
    from PIL import ImageFont
    key = (name, int(size))
    if key not in _FC:
        path = name if os.path.isabs(name) else os.path.join(FONTS, name + ".ttf")
        _FC[key] = ImageFont.truetype(path, int(size))
    return _FC[key]


def missing_glyphs(text, fname):
    from fontTools.ttLib import TTFont
    cm = TTFont(os.path.join(FONTS, fname + ".ttf")).getBestCmap()
    return sorted(set(c for c in text if not c.isspace() and ord(c) not in cm and ord(c) < 0x2000))


# ================================================================ время: исходник ↔ результат
def build_segments(E, words, duration):
    if not E["cut"] or not words:
        return [[0.0, round(duration, 3)]]
    groups, cur = [], [words[0]["s"], words[0]["e"]]
    for w in words[1:]:
        if w["s"] - cur[1] < E["pause"]:
            cur[1] = max(cur[1], w["e"])
        else:
            groups.append(cur); cur = [w["s"], w["e"]]
    groups.append(cur)
    segs = []
    for s, e in groups:
        s = max(0.0, s - E["pad_in"]); e = min(duration, e + E["pad_out"])
        if segs and s <= segs[-1][1] + 0.02:
            segs[-1][1] = max(segs[-1][1], e)
        else:
            segs.append([s, e])
    return [[round(s, 3), round(e, 3)] for s, e in segs if e - s > 0.12]


class TimeMap:
    def __init__(self, segs):
        self.segs, self.off, acc = segs, [], 0.0
        for s, e in segs:
            self.off.append(acc); acc += e - s
        self.total = acc

    def out(self, t):
        """время исходника → время результата (вырезанное прижимается к следующему куску)"""
        for (s, e), o in zip(self.segs, self.off):
            if t < s:
                return o
            if t <= e:
                return o + (t - s)
        return self.total

    def src(self, t):
        for (s, e), o in zip(self.segs, self.off):
            if t <= o + (e - s) + 1e-6:
                return s + max(0.0, t - o)
        return self.segs[-1][1]

    def seg_at(self, t):
        for i, ((s, e), o) in enumerate(zip(self.segs, self.off)):
            if t <= o + (e - s) + 1e-6:
                return i
        return len(self.segs) - 1


# ================================================================ кадрирование и зум
def face_center(faces, s, e, probe):
    """центр лица (в пикселях исходника) за отрезок s..e; None — лица нет"""
    if not faces:
        return None
    fit = faces["fw"] / float(probe["width"])
    pts = [((f["x0"] + f["x1"]) / 2 / fit, (f["y0"] + f["y1"]) / 2 / fit, (f["y1"] - f["y0"]) / fit)
           for f in faces["samples"] if s - 0.3 <= f["t"] <= e + 0.3 and f.get("x0") is not None]
    if not pts:
        return None
    pts.sort()
    m = pts[len(pts) // 2]
    return m


def crop_box(probe, z, fc):
    sw, sh = probe["width"], probe["height"]
    cw0 = min(sw, sh * 9 / 16.0); ch0 = cw0 * 16 / 9.0
    cw, ch = cw0 / z, ch0 / z
    fx, fy = (fc[0], fc[1]) if fc else (sw / 2.0, sh * 0.4)
    x = min(max(fx - cw / 2, 0), sw - cw)
    if z <= 1.001:
        y = min(max(fy - ch * 0.40, 0), sh - ch)
    else:
        y = min(max(fy - ch * 0.38, 0), sh - ch)
    ev = lambda v: int(round(v / 2.0)) * 2
    return ev(cw), ev(ch), ev(x), ev(y)


def assign_zoom(E, segs):
    zs, cur = [], 1.0
    for i, (s, e) in enumerate(segs):
        if i > 0 and e - s >= 0.9:
            cur = E["zoom_in"] if cur == 1.0 else 1.0
        zs.append(cur)
    return zs


def src_chain(probe):
    if probe.get("hdr"):
        return ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")
    return ""


def shot_filter(probe, E, z, fc):
    cw, ch, x, y = crop_box(probe, z, fc)
    f = src_chain(probe) + "crop=%d:%d:%d:%d,scale=%d:%d:flags=lanczos,setsar=1" % (cw, ch, x, y, W, H)
    if probe["width"] * (1.0 / z) < W * 0.9:
        f += ",unsharp=5:5:0.45"
    g = GRADES.get(E.get("grade") or "none")
    if g:
        f += "," + g
    return f


# ================================================================ графика
def shadow_layer(size, draw_fn, blur=7, off=(3, 4), alpha=165):
    from PIL import Image, ImageDraw, ImageFilter
    m = Image.new("L", size, 0)
    draw_fn(ImageDraw.Draw(m), off, 255)
    m = m.filter(ImageFilter.GaussianBlur(blur))
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    sh.putalpha(m.point(lambda v: v * alpha // 255))
    return sh


def draw_text_shadowed(img, xy, text, fnt, fill, anchor="ls", blur=7, alpha=165, off=(3, 4), stroke=0, halo=0):
    from PIL import ImageDraw

    def fn(d, o, v):
        d.text((xy[0] + o[0], xy[1] + o[1]), text, font=fnt, fill=v, anchor=anchor, stroke_width=stroke + halo)
    img.alpha_composite(shadow_layer(img.size, fn, blur, off, alpha))
    if halo:      # мягкий тёмный ореол вокруг букв — читается и на белой одежде
        img.alpha_composite(shadow_layer(img.size, fn, max(2, blur // 2), (0, 0), min(255, alpha)))
    ImageDraw.Draw(img).text(xy, text, font=fnt, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=fill)


def parse_title(text):
    toks = []
    for t in text.split():
        acc = "*" in t
        toks.append(dict(w=t.replace("*", ""), a=acc))
    # *два слова* → оба акцентные
    inside = False
    for t, raw in zip(toks, text.split()):
        st, en = raw.startswith("*"), raw.endswith("*") and len(raw) > 1
        if st and not en:
            inside = True; t["a"] = True
        elif inside:
            t["a"] = True
            if en:
                inside = False
    return toks


def title_layout(toks, scale=1.0, cy=None):
    """позиции слов заголовка (как в референсе): большая цифра слева, строка Oswald,
    акцент красным рукописным с нахлёстом, хвост — справа. Возвращает список
    (tok_index, kind, x, y_baseline, size) и рамку блока."""
    cy = cy if cy is not None else H * 0.66
    s_line, s_num, s_acc = 76 * scale, 230 * scale, 165 * scale
    has_num = bool(toks) and re.fullmatch(r"\d+[%+]?", toks[0]["w"])
    body = toks[1:] if has_num else toks
    first_acc = next((i for i, t in enumerate(body) if t["a"]), None)
    if first_acc is None:
        pre, acc, post = body, [], []
    else:
        last_acc = max(i for i, t in enumerate(body) if t["a"])
        pre, acc, post = body[:first_acc], body[first_acc:last_acc + 1], body[last_acc + 1:]
    fl, fa, fn = font(F_TITLE, s_line), font(F_SCRIPT, s_acc), font(F_NUM, s_num)
    sp = fl.getlength(" ")
    j = lambda ts, f: f.getlength(" ".join(t["w"] for t in ts))
    num_w = fn.getlength(toks[0]["w"]) + 14 * scale if has_num else 0
    # строки: pre (рядом с цифрой), acc (рукописный), post (справа)
    lines = []
    if pre:
        lines.append(("pre", pre, j(pre, fl)))
    if acc:
        lines.append(("acc", acc, j(acc, fa)))
    if post:
        lines.append(("post", post, j(post, fl)))
    if not lines:
        lines.append(("pre", [], 0))
    if not acc and len(pre) > 3 and j(pre, fl) > 640 * scale:      # без акцента: разбить на 2 строки
        k = len(pre) // 2
        lines = [("pre", pre[:k], j(pre[:k], fl)), ("post", pre[k:], j(pre[k:], fl))]
    block_w = num_w + max(l[2] for l in lines)
    lh = {"pre": s_line * 1.0, "acc": s_acc * 0.55, "post": s_line * 1.0}
    total_h = sum(lh[k] for k, _, _ in lines)
    if has_num:
        total_h = max(total_h, s_num * 0.78)
    x0 = (W - block_w) / 2.0
    y = cy - total_h / 2.0
    out, idx = [], {id(t): i for i, t in enumerate(toks)}
    if has_num:
        out.append((0, "num", x0, y + s_num * 0.74, s_num))
    for kind, ts, wdt in lines:
        y += lh[kind]
        if kind == "pre":
            x = x0 + num_w
        elif kind == "acc":
            x = x0 + num_w + (block_w - num_w - wdt) * 0.35
        else:
            x = x0 + block_w - wdt
        f = fa if kind == "acc" else fl
        for t in ts:
            out.append((idx[id(t)], kind, x, y, s_acc if kind == "acc" else s_line))
            x += f.getlength(t["w"]) + (f.getlength(" ") if kind == "acc" else sp)
    box = (x0, cy - total_h / 2.0 - s_line * 0.2, x0 + block_w, cy + total_h / 2.0 + s_line * 0.15)
    return out, box


def _ink_box(lay, toks):
    """реальные границы букв (рукописный шрифт выходит за свою ширину)"""
    xs0, xs1 = [], []
    for ti, kind, x, y, size in lay:
        f = font({"num": F_NUM, "acc": F_SCRIPT}.get(kind, F_TITLE), size)
        b = f.getbbox(toks[ti]["w"], anchor="ls", stroke_width=max(1, int(size / 70)) if kind == "acc" else 0)
        xs0.append(x + b[0]); xs1.append(x + b[2])
    return min(xs0), max(xs1)


def fit_title(toks, cy):
    sc = 1.0
    while sc > 0.5:
        lay, box = title_layout(toks, sc, cy)
        a, b = _ink_box(lay, toks)
        if a >= SAFE_L + 10 and b <= SAFE_R - 10:
            return lay, box
        if b - a <= SAFE_R - SAFE_L - 20:      # влезает по ширине — просто сдвинуть
            dx = (SAFE_L + 10 - a) if a < SAFE_L + 10 else (SAFE_R - 10 - b)
            lay = [(ti, k, x + dx, y, sz) for ti, k, x, y, sz in lay]
            return lay, (box[0] + dx, box[1], box[2] + dx, box[3])
        sc -= 0.05
    return title_layout(toks, sc, cy)


def draw_title(img, toks, k, cy):
    """нарисовать первые k слов заголовка"""
    lay, box = fit_title(toks, cy)
    for ti, kind, x, y, size in lay:
        if ti >= k:
            continue
        w = toks[ti]["w"]
        if kind == "num":
            draw_text_shadowed(img, (x, y), w, font(F_NUM, size), CREAM, blur=9, alpha=150)
        elif kind == "acc":
            draw_text_shadowed(img, (x, y), w, font(F_SCRIPT, size), RED, blur=6, alpha=150,
                               stroke=max(1, int(size / 70)))
        else:
            draw_text_shadowed(img, (x, y), w, font(F_TITLE, size), CREAM, blur=7, alpha=160)
    return box


_EMOJI = None


def emoji_font():
    global _EMOJI
    if _EMOJI is None:
        path = EMOJI_SYS if os.path.isfile(EMOJI_SYS) else \
            os.path.join(os.path.expanduser("~"), ".cache", "reels-podcast", "NotoColorEmoji.ttf")
        if not os.path.isfile(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            print("скачиваю шрифт эмодзи …")
            import urllib.request
            urllib.request.urlretrieve(EMOJI_URL, path + ".part"); os.replace(path + ".part", path)
        from PIL import ImageFont
        _EMOJI = ImageFont.truetype(path, 109)
    return _EMOJI


def draw_emoji(img, text, cx, cy, height):
    from PIL import Image, ImageDraw
    f = emoji_font()
    wd = int(f.getlength(text)) + 20
    tmp = Image.new("RGBA", (wd, 140), (0, 0, 0, 0))
    ImageDraw.Draw(tmp).text((10, 10), text, font=f, embedded_color=True)
    bb = tmp.getbbox()
    if not bb:
        return
    tmp = tmp.crop(bb)
    s = height / float(tmp.height)
    tmp = tmp.resize((max(1, int(tmp.width * s)), max(1, int(tmp.height * s))), Image.LANCZOS)
    img.alpha_composite(tmp, (int(cx - tmp.width / 2), int(cy - tmp.height / 2)))


def draw_sub(img, word, E):
    f = font(F_SUB, E["sub_size"])
    cy = H * E["sub_y"]
    w = word
    while f.getlength(w) > SAFE_R - SAFE_L and E["sub_size"] > 30:
        f = font(F_SUB, f.size - 4)
    draw_text_shadowed(img, (W / 2, cy), w, f, WHITE, anchor="mm", blur=6, alpha=200, off=(2, 3), halo=2)


def draw_point(img, n, side):
    f = font(F_NUM, 210)
    x = W * (0.2 if side == "left" else 0.8)
    draw_text_shadowed(img, (x, H * 0.335), str(n), f, CREAM, anchor="ms", blur=10, alpha=150)


def _ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def draw_sms(img, sms, p):
    """уведомление-сообщение. p: 0..1 въезд, 1 — стоит, 1..2 — уезжает вверх"""
    from PIL import Image, ImageDraw
    col = tuple(sms.get("color") or SMS_COLOR)
    bw, pad, r = SAFE_R - SAFE_L - 60, 34, 44
    x0 = SAFE_L + 30
    fb = font(F_SUB, int(sms.get("size", 58)))
    fh = font(F_SUB, 32)
    # перенос текста по ширине
    lines, cur = [], ""
    for w in sms["text"].split():
        t = (cur + " " + w).strip()
        if fb.getlength(t) > bw - 2 * pad and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    lines.append(cur)
    lh = int(fb.size * 1.18)
    bh = pad + 64 + 18 + lh * len(lines) + pad - 6
    card = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), r, fill=col + (238,))
    d.rounded_rectangle((1, 1, bw - 2, bh - 2), r, outline=(255, 255, 255, 46), width=2)
    # иконка «сообщения»: белый скруглённый квадрат с бордовым облачком
    ix, iy, isz = pad, pad, 64
    d.rounded_rectangle((ix, iy, ix + isz, iy + isz), 16, fill=(255, 255, 255, 255))
    d.ellipse((ix + 12, iy + 15, ix + isz - 12, iy + isz - 19), fill=col + (255,))
    d.polygon([(ix + 18, iy + isz - 26), (ix + 13, iy + isz - 11), (ix + 30, iy + isz - 22)], fill=col + (255,))
    d.text((ix + isz + 20, iy + isz / 2), sms.get("from", "Хабарлама").upper(), font=fh,
           fill=(255, 255, 255, 215), anchor="lm")
    d.text((bw - pad, iy + isz / 2), sms.get("when", "қазір"), font=fh, fill=(255, 255, 255, 170), anchor="rm")
    y = iy + isz + 18 + fb.size
    for ln in lines:
        d.text((pad, y), ln, font=fb, fill=(255, 255, 255, 255), anchor="ls"); y += lh
    # движение
    y0 = int(H * float(sms.get("y", 0.15)))
    if p < 1:
        k = _ease_out(p); dy = -(y0 + bh + 40) * (1 - k); a = min(1.0, p * 2.5)
    elif p > 1:
        k = _ease_out(p - 1); dy = -(y0 + bh + 40) * k; a = 1 - k
    else:
        dy, a = 0, 1.0
    if a < 1:
        card.putalpha(card.getchannel("A").point(lambda v: int(v * a)))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    m = Image.new("L", (bw + 80, bh + 80), 0)
    ImageDraw.Draw(m).rounded_rectangle((40, 46, 40 + bw, 46 + bh), r, fill=int(110 * a))
    from PIL import ImageFilter
    m = m.filter(ImageFilter.GaussianBlur(12))
    blk = Image.new("RGBA", m.size, (0, 0, 0, 255)); blk.putalpha(m)
    yy = y0 + int(dy) - 40
    if yy > -m.height:
        blk = blk.crop((0, max(0, -yy), blk.width, blk.height))
        sh.alpha_composite(blk, (x0 - 40, max(0, yy)))
    img.alpha_composite(sh)
    yc = y0 + int(dy)
    if yc < 0:
        card = card.crop((0, min(card.height, -yc), card.width, card.height)); yc = 0
    if card.height:
        img.alpha_composite(card, (x0, yc))


# ================================================================ состояние кадра во времени
def load_all(P):
    probe = jload(os.path.join(P["work"], "probe.json"), "probe.json (montazh-pro probe)")
    words = jload(os.path.join(P["work"], "words.json"), "words.json (montazh-pro words)")["words"]
    fp = os.path.join(P["work"], "faces.json")
    faces = jload(fp, "faces") if os.path.isfile(fp) else None
    return probe, words, faces


def match_title(toks, words):
    """привязать слова заголовка к первым произнесённым словам"""
    times, j = [], 0
    for t in toks:
        best, bi = 0.0, None
        for k in range(j, min(len(words), j + 6)):
            r = difflib.SequenceMatcher(None, norm(t["w"]), norm(words[k]["w"])).ratio()
            if norm(t["w"]).isdigit() and re.match(r"(тр|три|үш|3)", norm(words[k]["w"])) and t["w"] == "3":
                r = max(r, 0.9)
            if r > best:
                best, bi = r, k
        if bi is not None and best >= 0.6:
            times.append((words[bi]["s"], bi)); j = bi + 1
        else:
            times.append((None, None))
    # пропуски — равномерно между соседями
    known = [i for i, (s, _) in enumerate(times) if s is not None]
    if not known:
        t0 = words[0]["s"] if words else 0.0
        return [t0 + 0.45 * i for i in range(len(toks))], -1
    res = []
    for i, (s, _) in enumerate(times):
        if s is not None:
            res.append(s); continue
        a = max([k for k in known if k < i], default=None)
        b = min([k for k in known if k > i], default=None)
        if a is not None and b is not None:
            res.append(times[a][0] + (times[b][0] - times[a][0]) * (i - a) / float(b - a))
        elif a is not None:
            res.append(times[a][0] + 0.35 * (i - a))
        else:
            res.append(max(0.0, times[b][0] - 0.35 * (b - i)))
    last_word = max(bi for _, bi in times if bi is not None)
    return res, last_word


def timeline(P, E, probe, words, faces):
    segs = [s[:2] for s in E["segments"]]
    tm = TimeMap(segs)
    ev = []      # (out_s, out_e, kind, payload)
    first_sub = 0
    if E.get("title"):
        toks = parse_title(E["title"])
        tt, last = match_title(toks, words)
        first_sub = last + 1
        t_end = words[last]["e"] + 0.35 if last >= 0 else tt[-1] + 1.0
        t_end = max(t_end, tt[-1] + 0.6, tt[0] + E.get("title_min", 3.0))
        # слова, сказанные пока висит заголовок, субтитрами не дублируются
        first_sub = max(first_sub, 0)
        while first_sub < len(words) and words[first_sub]["s"] < t_end - 0.15:
            first_sub += 1
        if first_sub < len(words):
            t_end = max(t_end, words[first_sub]["s"])
        for i, t in enumerate(tt):
            ev.append((tm.out(t), tm.out(t_end), "title", i + 1))
    sms = E.get("sms")
    if sms and sms.get("text"):
        a0 = tm.out(float(sms.get("s", 0.0)))
        a1 = min(tm.total, a0 + float(sms.get("dur", 3.0)))
        fin, fout = 0.4, 0.3
        st_ = 1.0 / FPS
        t = a0
        while t < a0 + fin - 1e-6:          # въезд кадр за кадром
            ev.append((t, t + st_, "sms", round((t - a0 + st_) / fin, 3))); t += st_
        ev.append((a0 + fin, a1 - fout, "sms", 1.0))
        t = a1 - fout
        while t < a1 - 1e-6:                # уезжает вверх
            ev.append((t, t + st_, "sms", round(1 + (t - (a1 - fout) + st_) / fout, 3))); t += st_
        if sms.get("hide_subs", True):      # слова, которые в сообщении, субтитрами не дублировать
            while first_sub < len(words) and tm.out(words[first_sub]["s"]) < a1 - 0.15:
                first_sub += 1
    emo = {int(x["i"]): x["e"] for x in E.get("emoji", [])}
    for i in range(first_sub, len(words)):
        w = words[i]
        s = tm.out(w["s"])
        e = tm.out(w["e"]) + 0.30
        if i + 1 < len(words):
            e = min(e, tm.out(words[i + 1]["s"]))
        e = max(e, s + 0.12)
        ev.append((s, e, "sub", ("emoji", emo[i]) if i in emo else ("w", clean(w["w"]))))
    for p in E.get("points", []):
        ev.append((tm.out(p["s"]), tm.out(p["e"]), "point", str(p["n"])))
    for b in E.get("broll", []):
        ev.append((tm.out(b["s"]), tm.out(b["e"]), "broll", b))
    return tm, ev


def state_at(ev, t):
    st = dict(title=0, sub=None, point=None, broll=None, sms=None)
    for s, e, k, v in ev:
        if s <= t < e:
            if k == "title":
                st["title"] = max(st["title"], v)
            else:
                st[k] = v
    return st


def face_side(E, faces, probe):
    if not faces:
        return "left"
    xs = [(f["x0"] + f["x1"]) / 2.0 / faces["fw"] for f in faces["samples"] if f.get("x0") is not None]
    if not xs:
        return "left"
    xs.sort()
    return "right" if xs[len(xs) // 2] < 0.45 else "left"


def render_overlay(E, st, toks, side):
    from PIL import Image
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if st["point"] and not st["broll"] and not st["title"]:
        draw_point(img, st["point"], side)
    if st.get("sms") is not None and E.get("sms"):
        draw_sms(img, E["sms"], st["sms"])
    if st["title"] and toks:
        draw_title(img, toks, st["title"], H * E["title_y"])
    elif st["sub"]:
        kind, v = st["sub"]
        if kind == "emoji":
            draw_emoji(img, v, W / 2, H * E["sub_y"], E["sub_size"] * 1.2)
        else:
            draw_sub(img, v, E)
    return img


def state_key(st):
    return (st["title"], st["sub"], st["point"] if not st["broll"] else None, bool(st["broll"]), st.get("sms"))


# ================================================================ plan
def cmd_plan(a):
    P = project(a.video)
    probe, words, faces = load_all(P)
    if a.keep and os.path.isfile(P["edit"]):
        E = jload(P["edit"], "podcast.json")
        for k, v in DEFAULTS.items():
            E.setdefault(k, v)
    else:
        E = dict(DEFAULTS)
        old = jload(P["edit"], "") if os.path.isfile(P["edit"]) else {}
        for k in ("points", "broll", "emoji", "music", "title", "grade"):
            if old.get(k):
                E[k] = old[k]
    if a.title is not None:
        E["title"] = a.title or None
    if a.grade:
        E["grade"] = a.grade
    if a.no_cut:
        E["cut"] = False
    if E["grade"] not in GRADES:
        die("цветокоррекция: %s" % ", ".join(GRADES))
    segs = build_segments(E, words, probe["duration"])
    zs = assign_zoom(E, segs)
    E["segments"] = [[s, e, z] for (s, e), z in zip(segs, zs)]
    jsave(P["edit"], E)
    tm, ev = timeline(P, E, probe, words, faces)
    # отчёт
    print("исходник %.1f с → результат %.1f с (вырезано пауз: %.1f с, кусков: %d)"
          % (probe["duration"], tm.total, probe["duration"] - tm.total, len(segs)))
    print("крупность по кускам: %s" % " ".join("%.2f" % z for z in zs[:40]) + (" …" if len(zs) > 40 else ""))
    if E.get("title"):
        toks = parse_title(E["title"])
        miss = set()
        for t in toks:
            miss |= set(missing_glyphs(t["w"], F_SCRIPT if t["a"] else F_TITLE))
        tev = [e for e in ev if e[2] == "title"]
        print("заголовок: «%s» — слова появляются в %s с, исчезает в %.2f с"
              % (E["title"], ", ".join("%.2f" % e[0] for e in tev), tev[0][1]))
        if not any(t["a"] for t in toks):
            print("  (нет акцента: отметь главное слово *звёздочками* — оно будет красным рукописным)")
        if miss:
            print("  ВНИМАНИЕ: шрифт не рисует буквы: %s" % "".join(miss))
    else:
        print("заголовка нет (--title \"…*акцент*…\")")
    for k, name in (("points", "номера"), ("broll", "B-roll"), ("emoji", "эмодзи")):
        print("%s: %d" % (name, len(E.get(k) or [])))
    print("музыка: %s, цвет: %s, студийный звук: %s" % ((E.get("music") or {}).get("file", "нет"),
                                                      E["grade"], "да" if E["studio"] else "нет"))
    # подсказки для номеров пунктов
    hints = [(i, w) for i, w in enumerate(words)
             if re.match(r"^(перв|втор|трет|четв|пят|шест|бірінш|екінш|үшінш|төртінш|бесінш|\d+[-‑]?(ая|ой|й|ый|ші|шы)?$)",
                         norm(w["w"]))]
    if hints:
        print("возможные начала пунктов (индекс, сек исходника, слово): " +
              "; ".join("[%d] %.2f %s" % (i, w["s"], w["w"]) for i, w in hints[:12]))
    if a.words:
        print("\nслова (индекс  сек_исходника  слово):")
        for i, w in enumerate(words):
            print("[%d] %.2f %s" % (i, w["s"], w["w"]))
    print("план: %s" % P["edit"])


# ================================================================ кадр для эскиза/обложки
def grab(P, probe, E, faces, src_t, z, seg):
    from PIL import Image
    fc = face_center(faces, seg[0], seg[1], probe)
    out = os.path.join(P["work"], "grab.png")
    run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % src_t, "-i", P["src"], "-frames:v", "1",
         "-vf", shot_filter(probe, E, z, fc), out])
    return Image.open(out).convert("RGBA")


def grab_broll(P, b, t_in):
    from PIL import Image
    out = os.path.join(P["work"], "grab_b.png")
    path = b["file"] if os.path.isabs(b["file"]) else os.path.join(P["root"], b["file"])
    if re.search(r"\.(jpe?g|png|webp)$", path, re.I):
        im = Image.open(path).convert("RGB")
        s = max(W / float(im.width), H / float(im.height))
        im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
        l, t = (im.width - W) // 2, (im.height - H) // 2
        return im.crop((l, t, l + W, t + H)).convert("RGBA")
    run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (b.get("ss", 0) + t_in), "-i", path, "-frames:v", "1",
         "-vf", "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (W, H, W, H), out])
    return Image.open(out).convert("RGBA")


def draw_safe(img):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    d.rectangle((SAFE_L, SAFE_T, SAFE_R, SAFE_B), outline=(0, 255, 120, 200), width=3)


def cmd_sketches(a):
    from PIL import Image, ImageDraw
    P = project(a.video)
    probe, words, faces = load_all(P)
    E = jload(P["edit"], "podcast.json (запусти plan)")
    tm, ev = timeline(P, E, probe, words, faces)
    toks = parse_title(E["title"]) if E.get("title") else []
    side = face_side(E, faces, probe)
    picks = []
    tev = [e for e in ev if e[2] == "title"]
    if tev:
        picks += [(tev[0][0] + 0.05, "заголовок: начало"), (tev[0][1] - 0.05, "заголовок целиком")]
    sev = [e for e in ev if e[2] == "sms"]
    if sev:
        picks += [(sev[2][0] + 0.01, "сообщение въезжает"), (sev[len(sev) // 2][0] + 0.3, "сообщение")]
    for e in ev:
        if e[2] == "point":
            picks.append((e[0] + 0.4, "номер %s" % e[3])); break
    for e in ev:
        if e[2] == "broll":
            picks.append(((e[0] + e[1]) / 2, "B-roll")); break
    subs = [e for e in ev if e[2] == "sub"]
    zoomed = [i for i, s in enumerate(E["segments"]) if s[2] > 1.0]
    if zoomed:
        i = zoomed[len(zoomed) // 2]
        picks.append((tm.off[i] + (E["segments"][i][1] - E["segments"][i][0]) / 2, "крупный план"))
    k = 0
    while len(picks) < 8 and subs:
        e = subs[int((k + 0.5) * len(subs) / 8.0) % len(subs)]
        picks.append(((e[0] + e[1]) / 2, "субтитр")); k += 1
    picks = sorted(picks[:8])
    tiles = []
    problems = []
    for t, label in picks:
        st = state_at(ev, t)
        si = tm.seg_at(t)
        seg = E["segments"][si]
        if st["broll"]:
            base = grab_broll(P, st["broll"], t - tm.out(st["broll"]["s"]))
        else:
            base = grab(P, probe, E, faces, tm.src(t), seg[2], seg)
        ov = render_overlay(E, st, toks, side)
        bb = ov.getbbox()
        if bb and (bb[0] < SAFE_L - 5 or bb[2] > SAFE_R + 5 or bb[1] < SAFE_T - 5 or bb[3] > SAFE_B + 5):
            problems.append("%.1f с (%s): текст выходит за безопасную зону" % (t, label))
        base.alpha_composite(ov)
        draw_safe(base)
        im = base.convert("RGB").resize((360, 640), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 360, 30), fill=(0, 0, 0))
        d.text((8, 5), "%.1f с · %s · %d%%" % (t, label, round(seg[2] * 100)), font=font(F_SUB, 18), fill=WHITE)
        tiles.append(im)
    sheet = Image.new("RGB", (360 * 4 + 30, 640 * 2 + 20), (20, 20, 20))
    for i, im in enumerate(tiles):
        sheet.paste(im, (6 + (i % 4) * 366, 6 + (i // 4) * 646))
    out = os.path.join(P["root"], "Эскизы", "%s_podcast_эскизы.jpg" % P["name"])
    sheet.save(out, quality=90)
    print("эскизы: %s" % out)
    print("ПРОВЕРКА: " + ("всё ок" if not problems else "; ".join(problems)))


# ================================================================ render
def build_overlay_stream(P, E, ev, tm, toks, side):
    """уникальные состояния графики → PNG + ffconcat с длительностями"""
    d = os.path.join(P["work"], "ov")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    cuts = sorted(set([0.0, tm.total] + [x for e in ev for x in (e[0], e[1]) if 0 <= x <= tm.total]))
    cache, lines = {}, ["ffconcat version 1.0"]
    for a_, b_ in zip(cuts, cuts[1:]):
        if b_ - a_ < 1e-3:
            continue
        st = state_at(ev, (a_ + b_) / 2)
        key = state_key(st)
        if key not in cache:
            p = os.path.join(d, "s%04d.png" % len(cache))
            render_overlay(E, st, toks, side).save(p)
            cache[key] = p
        lines += ["file '%s'" % cache[key], "duration %.4f" % (b_ - a_)]
    lines.append("file '%s'" % cache[key])
    path = os.path.join(d, "list.ffconcat")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("графика: %d уникальных кадров" % len(cache))
    return path


def render_audio(P, E, probe, tm):
    segs = [s[:2] for s in E["segments"]]
    parts, fl = [], []
    for i, (s, e) in enumerate(segs):
        d = e - s
        fd = min(0.012, d / 4)
        fl.append("[0:a]atrim=%.4f:%.4f,asetpts=PTS-STARTPTS,afade=t=in:d=%.3f,afade=t=out:st=%.4f:d=%.3f[a%d]"
                  % (s, e, fd, d - fd, fd, i))
        parts.append("[a%d]" % i)
    chain = "".join(parts) + "concat=n=%d:v=0:a=1,aresample=48000,aformat=channel_layouts=stereo" % len(parts)
    if E["studio"]:
        chain += "," + VOICE_CHAIN
    fl.append(chain + "[v]")
    raw = os.path.join(P["work"], "voice_raw.wav")
    script = os.path.join(P["work"], "afilter.txt")
    with open(script, "w") as f:
        f.write(";\n".join(fl))
    run(["ffmpeg", "-v", "error", "-y", "-i", P["src"], "-filter_complex_script", script, "-map", "[v]",
         "-c:a", "pcm_s16le", raw])
    # двухпроходная нормализация громкости
    st = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af",
                         "loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"],
                        stderr=subprocess.PIPE, text=True).stderr
    m = json.loads(st[st.rfind("{"):st.rfind("}") + 1])
    voice = os.path.join(P["work"], "voice.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
         "loudnorm=I=-14:TP=-1.5:LRA=7:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:"
         "offset=%s:linear=true,aresample=48000" % (m["input_i"], m["input_tp"], m["input_lra"],
                                                    m["input_thresh"], m["target_offset"]),
         "-c:a", "pcm_s16le", voice])
    mus = E.get("music")
    if not mus or not mus.get("file"):
        return voice
    mpath = mus["file"] if os.path.isabs(mus["file"]) else os.path.join(P["root"], mus["file"])
    if not os.path.isfile(mpath):
        die("нет файла музыки: %s" % mpath)
    lvl = -14 + float(mus.get("db", -22))
    dur = tm.total
    mix = os.path.join(P["work"], "mix.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-stream_loop", "-1", "-i", mpath, "-filter_complex",
         "[1:a]atrim=0:%.3f,aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=%.1f:TP=-6,"
         "afade=t=in:d=0.6,afade=t=out:st=%.3f:d=1.5[m];"
         "[0:a]asplit=2[v1][v2];[m][v2]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=350[md];"
         "[v1][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:level=false[o]"
         % (dur, lvl, max(0, dur - 1.5)), "-map", "[o]", "-c:a", "pcm_s16le", mix])
    return mix


def cmd_render(a):
    P = project(a.video)
    probe, words, faces = load_all(P)
    E = jload(P["edit"], "podcast.json (запусти plan)")
    tm, ev = timeline(P, E, probe, words, faces)
    toks = parse_title(E["title"]) if E.get("title") else []
    side = face_side(E, faces, probe)
    print("звук: студийная обработка и громкость −14 LUFS …")
    audio = render_audio(P, E, probe, tm)
    ovl = build_overlay_stream(P, E, ev, tm, toks, side)
    inputs = ["-i", P["src"], "-i", audio, "-f", "concat", "-safe", "0", "-i", ovl]
    fl, parts = [], []
    for i, (s, e, z) in enumerate(E["segments"]):
        fc = face_center(faces, s, e, probe)
        fl.append("[0:v]trim=%.4f:%.4f,setpts=PTS-STARTPTS,%s,fps=%d,format=yuv420p[v%d]"
                  % (s, e, shot_filter(probe, E, z, fc), FPS, i))
        parts.append("[v%d]" % i)
    fl.append("".join(parts) + "concat=n=%d:v=1:a=0[base]" % len(parts))
    cur, n_in = "base", 3
    for j, b in enumerate(E.get("broll", [])):
        path = b["file"] if os.path.isabs(b["file"]) else os.path.join(P["root"], b["file"])
        if not os.path.isfile(path):
            die("нет файла B-roll: %s" % path)
        s_out, e_out = tm.out(b["s"]), tm.out(b["e"])
        if re.search(r"\.(jpe?g|png|webp)$", path, re.I):
            inputs += ["-loop", "1", "-t", "%.3f" % (e_out - s_out + 0.1), "-i", path]
            zoom = ",zoompan=z='min(1+0.0015*on,1.08)':d=1:s=%dx%d:fps=%d" % (W, H, FPS)
        else:
            inputs += ["-ss", "%.3f" % b.get("ss", 0), "-t", "%.3f" % (e_out - s_out + 0.1), "-i", path]
            zoom = ""
        fl.append("[%d:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1%s,fps=%d,"
                  "format=yuv420p,setpts=PTS-STARTPTS+%.4f/TB[b%d]" % (n_in, W, H, W, H, zoom, FPS, s_out, j))
        fl.append("[%s][b%d]overlay=eof_action=pass:enable='between(t,%.4f,%.4f)'[o%d]"
                  % (cur, j, s_out, e_out, j))
        cur, n_in = "o%d" % j, n_in + 1
    fl.append("[2:v]fps=%d,format=rgba[g];[%s][g]overlay=eof_action=pass:format=auto,format=yuv420p[vout]" % (FPS, cur))
    script = os.path.join(P["work"], "vfilter.txt")
    with open(script, "w") as f:
        f.write(";\n".join(fl))
    out = next_version(os.path.join(P["root"], "Готовые"), P["name"] + "_podcast", ".mp4")
    dur = tm.total
    vbr = max(2500, int((a.max_mb * 8 * 1024 * 0.93) / dur - 200))
    print("видео: %d кусков, %d B-roll, длительность %.1f с → %s" % (len(parts), len(E.get("broll", [])), dur,
                                                                   os.path.basename(out)))
    run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex_script", script, "-map", "[vout]",
         "-map", "1:a", "-t", "%.3f" % dur, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-maxrate", "%dk" % min(vbr, 16000), "-bufsize", "%dk" % (2 * min(vbr, 16000)), "-pix_fmt", "yuv420p",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    mb = os.path.getsize(out) / 1048576.0
    ln = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-af", "ebur128=peak=true", "-f", "null", "-"],
                        stderr=subprocess.PIPE, text=True).stderr
    li = re.findall(r"I:\s+(-?[\d.]+) LUFS", ln); tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", ln)
    print("ГОТОВО: %s — %.1f с, %.1f МБ, громкость %s LUFS, пик %s dBFS"
          % (out, dur, mb, li[-1] if li else "?", tp[-1] if tp else "?"))


# ================================================================ обложка
def cmd_cover(a):
    from PIL import Image
    P = project(a.video)
    probe, words, faces = load_all(P)
    E = jload(P["edit"], "podcast.json (запусти plan)") if os.path.isfile(P["edit"]) else dict(DEFAULTS)
    for k, v in DEFAULTS.items():
        E.setdefault(k, v)
    seg = next((s for s in E.get("segments", []) if s[0] <= a.t <= s[1]), [a.t - 1, a.t + 1, 1.0])
    img = grab(P, probe, E, faces, a.t, 1.0, seg)
    from PIL import Image as I
    shade = I.new("RGBA", (W, H), (0, 0, 0, 0))
    from PIL import ImageDraw
    d = ImageDraw.Draw(shade)
    for y in range(int(H * 0.45), H):
        d.line((0, y, W, y), fill=(0, 0, 0, int(150 * (y - H * 0.45) / (H * 0.55))))
    img.alpha_composite(shade)
    toks = parse_title(a.title)
    draw_title(img, toks, len(toks), H * a.y)
    out = next_version(os.path.join(P["root"], "Готовые"), P["name"] + "_обложка", ".png")
    img.convert("RGB").save(out)
    print("обложка: %s" % out)


def cmd_fonts_test(a):
    for f in (F_TITLE, F_NUM, F_SCRIPT, F_SUB):
        m = missing_glyphs(a.text, f)
        print("%-20s %s" % (f, "все буквы есть" if not m else "НЕТ: " + "".join(m)))


def main():
    ap = argparse.ArgumentParser(description="reels-podcast")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("plan"); p.add_argument("video"); p.add_argument("--title")
    p.add_argument("--keep", action="store_true"); p.add_argument("--grade")
    p.add_argument("--no-cut", action="store_true"); p.add_argument("--words", action="store_true")
    p = sp.add_parser("sketches"); p.add_argument("video")
    p = sp.add_parser("render"); p.add_argument("video"); p.add_argument("--max-mb", type=float, default=90)
    p = sp.add_parser("cover"); p.add_argument("video"); p.add_argument("--t", type=float, required=True)
    p.add_argument("--title", required=True); p.add_argument("--y", type=float, default=0.70)
    p = sp.add_parser("fonts-test"); p.add_argument("text")
    a = ap.parse_args()
    {"plan": cmd_plan, "sketches": cmd_sketches, "render": cmd_render, "cover": cmd_cover,
     "fonts-test": cmd_fonts_test}[a.cmd](a)


if __name__ == "__main__":
    # пакеты (PIL, fontTools) стоят в окружении montazh-pro
    venv_py = "/opt/mzpro/bin/python"
    try:
        import PIL  # noqa
        import fontTools  # noqa
    except ImportError:
        alt = venv_py if os.path.isfile(venv_py) else os.path.expanduser("~/.mzpro/bin/python")
        if os.path.isfile(alt) and os.path.realpath(alt) != os.path.realpath(sys.executable):
            os.execv(alt, [alt] + sys.argv)
        die("нет пакетов: запусти `python3 .claude/skills/montazh-pro/scripts/pro.py setup`")
    main()
