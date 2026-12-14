# -*- coding: utf-8 -*-
"""Вставка «как это монтируется»: белый экран, телефон с видео, монтажный стол,
курсор загружает видео, режет лишнее, ставит субтитры и эффекты (как в референсе)."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
LABELS = dict(upload="Видео жүктеу", cut="Артығын қырқу", subs="Субтитр", fx="Эффекттер")


def _ease(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def _eo(x):
    x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3


class UIInsert:
    def __init__(self, painter, el, font, acc, thumbs):
        self.p, self.el, self.font, self.acc = painter, el, font, tuple(int(c) for c in acc)
        self.thumbs = thumbs
        self.bg = self._background()
        rnd = random.Random(3)
        self.wave = [0.25 + 0.75 * abs(math.sin(i * 0.37)) * rnd.uniform(0.4, 1) for i in range(120)]
        ph = el.get("phases") or [["upload", el["s"]], ["cut", None], ["subs", None], ["fx", None]]
        n = len(ph); d = (el["e"] - el["s"]) / n
        self.ph = [(k, s if s is not None else el["s"] + i * d) for i, (k, s) in enumerate(ph)]

    def _background(self):
        bg = Image.new("RGB", (W, H), (246, 246, 243))
        d = ImageDraw.Draw(bg)
        for y in range(20, H, 44):
            for x in range(20, W, 44):
                d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(222, 222, 218))
        glow = Image.new("L", (W, H), 0)
        g = ImageDraw.Draw(glow)
        for cx, cy, r in ((230, 1830, 420), (840, 1790, 380), (560, 1960, 520)):
            g.ellipse((cx - r, cy - r * 0.45, cx + r, cy + r * 0.45), fill=120)
        glow = glow.filter(ImageFilter.GaussianBlur(110))
        lime = Image.new("RGB", (W, H), self.acc)
        return Image.composite(lime, bg, glow)

    def phase(self, t):
        cur, s0 = self.ph[0]
        nxt = self.el["e"]
        for i, (k, s) in enumerate(self.ph):
            if t >= s:
                cur, s0 = k, s
                nxt = self.ph[i + 1][1] if i + 1 < len(self.ph) else self.el["e"]
        return cur, (t - s0) / max(0.1, nxt - s0)

    # ------------------------------------------------------------------ рисунок
    def pill(self, d, x, y, text, size=30, on=False):
        f = self.font("Montserrat-Bold", size)
        w = f.getlength(text) + 44; h = size + 30
        d.rounded_rectangle((x, y, x + w, y + h), radius=h / 2, fill=self.acc if on else (32, 32, 34))
        d.text((x + w / 2, y + h / 2), text, font=f, anchor="mm", fill=(17, 17, 17) if on else (255, 255, 255))
        return x + w, y + h

    def star(self, d, x, y, r, a=255):
        q = r * 0.22
        d.polygon([(x, y - r), (x + q, y - q), (x + r, y), (x + q, y + q), (x, y + r), (x - q, y + q), (x - r, y), (x - q, y - q)],
                  fill=self.acc + (a,))

    def cursor(self, d, x, y, press=0.0):
        s = 1.0 - 0.15 * press
        pts = [(0, 0), (0, 46), (12, 35), (21, 55), (30, 51), (21, 32), (37, 32)]
        pts = [(x + px * s, y + py * s) for px, py in pts]
        d.polygon(pts, fill=(255, 255, 255), outline=(20, 20, 20))
        d.line(pts + [pts[0]], fill=(20, 20, 20), width=3)
        if press > 0:
            r = 26 + 30 * press
            d.ellipse((x - r, y - r, x + r, y + r), outline=self.acc + (int(255 * (1 - press)),), width=5)

    def render(self, video_frame, t):
        """video_frame: кадр 1080x1920 (RGB uint8) — что показывать в телефоне"""
        el = self.el
        ph, u = self.phase(t)
        img = self.bg.copy()
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        # телефон
        k_in = _eo((t - el["s"]) / 0.45)
        PW, PH = 290, 516
        px, py = 540 - PW / 2 + 10, 330 + (1 - k_in) * 60
        ImageDraw.Draw(img).rounded_rectangle((px - 11, py - 11, px + PW + 11, py + PH + 11), radius=48, fill=(22, 22, 24))
        if ph == "upload" and u < 0.75:
            scr = Image.new("RGB", (PW, PH), (40, 40, 44))
            sd = ImageDraw.Draw(scr)
            prog = _ease(u / 0.7)
            sd.ellipse((PW / 2 - 60, PH / 2 - 110, PW / 2 + 60, PH / 2 + 10), fill=self.acc)
            ax, ay = PW / 2, PH / 2 - 50
            sd.polygon([(ax, ay - 34), (ax - 28, ay), (ax - 10, ay), (ax - 10, ay + 30), (ax + 10, ay + 30), (ax + 10, ay), (ax + 28, ay)], fill=(17, 17, 17))
            sd.rounded_rectangle((40, PH / 2 + 50, PW - 40, PH / 2 + 66), radius=8, fill=(80, 80, 86))
            sd.rounded_rectangle((40, PH / 2 + 50, 40 + max(16, (PW - 80) * prog), PH / 2 + 66), radius=8, fill=self.acc)
            sd.text((PW / 2, PH / 2 + 104), "%d%%" % int(prog * 100), font=self.font("Montserrat-Bold", 34), anchor="mm", fill=(255, 255, 255))
        else:
            scr = Image.fromarray(video_frame).resize((PW, PH), Image.BILINEAR)
        m = Image.new("L", (PW, PH), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, PW - 1, PH - 1), radius=42, fill=255)
        img.paste(scr, (int(px), int(py)), m)
        # субтитр внутри телефона
        if ph in ("subs", "fx"):
            k = _eo(u / 0.3) if ph == "subs" else 1
            f = self.font("Montserrat-Black", 30)
            tw = f.getlength("СУБТИТР") + 30
            sx, sy = px + PW / 2 - tw / 2, py + PH * 0.62 + (1 - k) * 20
            d.rounded_rectangle((sx, sy, sx + tw * k, sy + 50), radius=8, fill=self.acc + (int(255 * k),))
            if k > 0.6:
                d.text((sx + tw / 2, sy + 25), "СУБТИТР", font=f, anchor="mm", fill=(17, 17, 17))
        # кнопки слева
        lx = px - 250
        self.pill(d, lx, py + 40, "00:00:%02d" % int(4 + (t - el["s"]) * 2), 28)
        fx_on = ph == "fx"
        self.pill(d, lx, py + 120, "✦ " + LABELS["fx"] if False else LABELS["fx"], 28, on=fx_on)
        d.ellipse((lx + 40, py + 210, lx + 100, py + 270), fill=(32, 32, 34))
        d.text((lx + 70, py + 238), "+", font=self.font("Montserrat-Bold", 44), anchor="mm", fill=self.acc if ph == "upload" else (255, 255, 255))
        # панель справа
        rx = px + PW + 40
        d.rounded_rectangle((rx, py + 10, rx + 84, py + 480), radius=42, fill=(32, 32, 34))
        icons = ["cut", "subs", "img", "fx", "music"]
        for i, ic in enumerate(icons):
            cy = py + 80 + i * 92
            on = ic == ph
            if on:
                d.ellipse((rx + 8, cy - 34, rx + 76, cy + 34), fill=self.acc)
            col = (17, 17, 17) if on else (235, 235, 235)
            cx = rx + 42
            if ic == "cut":
                d.ellipse((cx - 18, cy + 4, cx - 6, cy + 16), outline=col, width=3)
                d.ellipse((cx + 6, cy + 4, cx + 18, cy + 16), outline=col, width=3)
                d.line((cx - 9, cy + 6, cx + 12, cy - 18), fill=col, width=3)
                d.line((cx + 9, cy + 6, cx - 12, cy - 18), fill=col, width=3)
            elif ic == "subs":
                d.text((cx, cy), "T", font=self.font("Montserrat-Black", 38), anchor="mm", fill=col)
            elif ic == "img":
                d.rounded_rectangle((cx - 18, cy - 14, cx + 18, cy + 14), radius=4, outline=col, width=3)
                d.polygon([(cx - 14, cy + 10), (cx - 2, cy - 4), (cx + 14, cy + 10)], fill=col)
            elif ic == "fx":
                q = 5
                d.polygon([(cx, cy - 20), (cx + q, cy - q), (cx + 20, cy), (cx + q, cy + q), (cx, cy + 20), (cx - q, cy + q), (cx - 20, cy), (cx - q, cy - q)], fill=col)
            else:
                d.ellipse((cx - 14, cy + 4, cx - 2, cy + 16), fill=col)
                d.line((cx - 3, cy + 10, cx - 3, cy - 18), fill=col, width=3)
                d.line((cx - 3, cy - 18, cx + 14, cy - 12), fill=col, width=3)
        # монтажный стол
        ty = py + PH + 40
        TX0, TX1 = 110, 970
        d.rounded_rectangle((TX0, ty, TX1, ty + 236), radius=26, fill=(30, 30, 33))
        sx0, sx1, sy = TX0 + 40, TX1 - 30, ty + 30
        if ph != "upload" or u > 0.75:
            kk = 1.0 if ph != "upload" else _eo((u - 0.75) / 0.25)
            n = len(self.thumbs); tw_ = (sx1 - sx0) / n
            for i, th in enumerate(self.thumbs):
                if i / n > kk:
                    break
                lay.paste(th.resize((int(tw_) - 2, 70)), (int(sx0 + i * tw_), int(sy)))
            # красные «лишние» куски → вырезаются
            if ph == "cut":
                for j, (a, b) in enumerate(((0.18, 0.27), (0.52, 0.6), (0.8, 0.86))):
                    al = int(200 * (1 - _ease((u - 0.55) / 0.4))) if u > 0.55 else int(200 * _eo(u / 0.25 - j * 0.3))
                    if al > 0:
                        d.rectangle((sx0 + a * (sx1 - sx0), sy - 4, sx0 + b * (sx1 - sx0), sy + 74), fill=(255, 64, 64, al), outline=(255, 64, 64))
            # слова-субтитры на дорожке
            if ph in ("subs", "fx"):
                k = 1 if ph == "fx" else _eo(u / 0.8)
                f = self.font("Montserrat-Bold", 20)
                x = sx0
                for i, wd in enumerate(["сөз", "монтаж", "Claude", "видео", "субтитр", "эффект", "дайын"]):
                    if i / 7 > k:
                        break
                    w = f.getlength(wd) + 20
                    d.rounded_rectangle((x, sy + 84, x + w, sy + 114), radius=8, fill=(60, 60, 64))
                    d.text((x + w / 2, sy + 99), wd, font=f, anchor="mm", fill=(240, 240, 240))
                    x += w + 8
            # волна звука
            wy = sy + 165
            for i, a in enumerate(self.wave):
                x = sx0 + i * (sx1 - sx0) / len(self.wave)
                d.line((x, wy - a * 26, x, wy + a * 26), fill=(120, 120, 126), width=3)
            # бегунок
            prog = ((t - el["s"]) / max(0.5, el["e"] - el["s"]))
            hx = sx0 + (sx1 - sx0) * prog
            d.line((hx, sy - 14, hx, sy + 200), fill=self.acc, width=4)
            d.ellipse((hx - 10, sy - 26, hx + 10, sy - 6), fill=self.acc)
        # искорки на этапе эффектов
        if ph == "fx":
            rnd = random.Random(int(t * 4))
            for i in range(9):
                ang = i / 9 * 2 * math.pi
                ph_ = (t * 1.3 + i * 0.37) % 1.0
                r = 22 * math.sin(math.pi * ph_)
                if r > 2:
                    self.star(d, px + PW / 2 + math.cos(ang) * (PW / 2 + 70), py + PH / 2 + math.sin(ang) * (PH / 2 + 40), r)
        # курсор: где нажимаем на каждом этапе
        targets = dict(upload=(lx + 70, py + 240), cut=(rx + 42, py + 80), subs=(rx + 42, py + 172), fx=(lx + 120, py + 150))
        tx, ty_ = targets[ph]
        prev = None
        for i, (k, s) in enumerate(self.ph):
            if k == ph and i > 0:
                prev = targets[self.ph[i - 1][0]]
        if prev is None:
            prev = (tx + 160, ty_ + 260)
        mv = _ease(u / 0.35)
        cx = prev[0] + (tx - prev[0]) * mv
        cy = prev[1] + (ty_ - prev[1]) * mv
        press = max(0.0, 1 - abs((u - 0.42) / 0.08)) if 0.34 < u < 0.5 else 0.0
        self.cursor(d, cx, cy, press)
        # подпись этапа под столом
        img = img.convert("RGBA")
        img.alpha_composite(lay)
        return np.asarray(img.convert("RGB")).astype(np.float32)
