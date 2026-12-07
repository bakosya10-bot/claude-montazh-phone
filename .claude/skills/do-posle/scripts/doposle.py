#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""do-posle — видео «До / После» по референсу reference/doposle_ref.mp4.

Светло-серый фон, слева маленькая карточка «До» (исходник как есть), справа большая
«После» (готовый монтаж), обе со скруглёнными углами и мягкой тенью, подписи жирным
чёрным над карточками. Видео идут синхронно, звук — из «После» (+ тихая музыка по желанию).

Синхронизация: если «После» сделан скилами (reels-podcast), паузы в нём вырезаны —
«До» режется по тем же кускам из .montazh/<исходник>/podcast.json, поэтому губы совпадают.

Команды (из корня проекта):
  sketch <до> <после> [--labels "До,После"]            — Эскизы/<после>_допосле_эскиз.jpg
  render <до> <после> [--labels …] [--music файл|pad|none] [--music-db -24] [--max-mb 90]
                                                        — Готовые/<после>_допосле_vN.mp4
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(SKILL, "fonts")
F_PILL, F_CTA, F_CORNER = "Montserrat-ExtraBold", "Montserrat-Medium", "Montserrat-Medium"
W, H, FPS = 1080, 1920, 30
BG = (159, 18, 20)                         # тёмно-красный фон референса
GRID = (172, 34, 36)                       # линии сетки чуть светлее
WHITE, RED = (255, 255, 255), (170, 18, 24)
# раскладка как в референсе (720×1280 × 1.5)
BEFORE = dict(x=80, y=570, w=375, h=667, r=22, pill_y=500)
AFTER = dict(x=498, y=417, w=497, h=888, r=24, pill_y=340)
CTA_Y = 1413                               # центр первой строки призыва


def font(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(os.path.join(FONTS, name + ".ttf"), int(size))


def die(m):
    print("ОШИБКА: " + m); sys.exit(1)


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    if p.returncode != 0:
        die("команда упала: %s\n%s" % (" ".join(cmd[:8]), p.stderr[-3000:]))
    return p


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout)


def next_version(folder, stem, ext):
    n = 0
    for p in glob.glob(os.path.join(folder, glob.escape(stem) + "_v*" + ext)):
        m = re.search(r"_v(\d+)" + re.escape(ext) + "$", p)
        n = max(n, int(m.group(1))) if m else n
    return os.path.join(folder, "%s_v%d%s" % (stem, n + 1, ext))


def find_segments(before, after):
    """куски исходника, из которых собран «После» (если он сделан скилами)"""
    name = os.path.splitext(os.path.basename(before))[0]
    for f in ("podcast.json",):
        p = os.path.join(os.getcwd(), ".montazh", name, f)
        if os.path.isfile(p):
            segs = json.load(open(p, encoding="utf-8")).get("segments")
            if segs:
                tot = sum(e - s for s, e, *_ in segs)
                if abs(tot - duration(after)) < 0.6:
                    return [(s, e) for s, e, *_ in segs]
                print("внимание: куски из %s не совпадают по длине с «После» (%.1f vs %.1f с)"
                      % (p, tot, duration(after)))
    return None


def rounded_mask(w, h, r, path):
    from PIL import Image, ImageDraw
    m = Image.new("L", (w * 4, h * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), r * 4, fill=255)
    m.resize((w, h), Image.LANCZOS).save(path)


def pill(d, x, y, text, size=40):
    """белая «таблетка» с красной точкой и красным жирным текстом (левый край x, верх y)"""
    f = font(F_PILL, size)
    h = int(size * 1.4); pad = int(size * 0.55); dot = int(size * 0.32)
    w = int(pad + dot + size * 0.35 + f.getlength(text) + pad)
    d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=WHITE)
    cy = y + h / 2
    d.ellipse((x + pad, cy - dot / 2, x + pad + dot, cy + dot / 2), fill=RED)
    d.text((x + pad + dot + size * 0.35, cy), text, font=f, fill=RED, anchor="lm")


def cta(d, text, y, size=50):
    """призыв: строки через «|», слово в [скобках] — белая плашка с красным текстом"""
    for k, line in enumerate(text.split("|")):
        parts = re.split(r"(\[[^\]]+\])", line.strip())
        segs = [(p[1:-1], True) if p.startswith("[") else (p, False) for p in parts if p]
        fn, fb = font(F_CTA, size), font(F_PILL, size)
        total = sum((fb if hl else fn).getlength(t) + (size * 0.5 if hl else 0) for t, hl in segs)
        x = (W - total) / 2; yy = y + k * size * 1.15
        for t, hl in segs:
            f = fb if hl else fn
            if hl:
                tw = f.getlength(t)
                d.rectangle((x + size * 0.08, yy - size * 0.62, x + tw + size * 0.42, yy + size * 0.5), fill=WHITE)
                d.text((x + size * 0.25, yy), t, font=f, fill=RED, anchor="lm")
                x += tw + size * 0.5
            else:
                d.text((x, yy), t, font=f, fill=WHITE, anchor="lm")
                x += f.getlength(t)


def background(labels, path, cta_text="", corners=("", "")):
    """красный фон с сеткой + тени карточек + таблетки + призыв + подписи в углах"""
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 45):
        d.line((x, 0, x, H), fill=GRID, width=1)
    for y in range(0, H, 45):
        d.line((0, y, W, y), fill=GRID, width=1)
    sh = Image.new("L", (W, H), 0)
    ds = ImageDraw.Draw(sh)
    for c in (AFTER, BEFORE):
        ds.rounded_rectangle((c["x"] + 6, c["y"] + 14, c["x"] + c["w"] - 6, c["y"] + c["h"] + 16), c["r"], fill=150)
    sh = sh.filter(ImageFilter.GaussianBlur(20))
    img.paste(Image.new("RGB", (W, H), (60, 0, 4)), (0, 0), sh)
    d = ImageDraw.Draw(img)
    pill(d, BEFORE["x"] - 2, BEFORE["pill_y"], labels[0], 38)
    pill(d, AFTER["x"] - 2, AFTER["pill_y"], labels[1], 40)
    if cta_text:
        cta(d, cta_text, CTA_Y)
    fc = font(F_CORNER, 30)
    if corners[0]:
        d.text((82, 240), corners[0], font=fc, fill=(222, 160, 160), anchor="lm")
    if corners[1]:
        d.text((W - 82, 240), corners[1], font=fc, fill=(222, 160, 160), anchor="rm")
    img.save(path)


def card_chain(label, w, h, extra=""):
    return ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1%s,fps=%d,format=rgba"
            % (w, h, w, h, extra, FPS))


def make_pad(path, dur):
    """тихая эмбиент-подложка (синтез, без авторских прав): Am–F–C–G, мягкие аккорды"""
    import numpy as np
    sr = 48000
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (130.81, 196.0, 261.63), (196.0, 246.94, 293.66)]
    bar = 4.0
    n = int(dur * sr) + sr
    t = np.arange(n) / sr
    out = np.zeros((n, 2))
    for k in range(int(dur / bar) + 2):
        a, b = int(k * bar * sr), min(n, int((k + 1) * bar * sr + sr))
        if a >= n:
            break
        tt = t[a:b] - k * bar
        env = np.minimum(1, tt / 1.2) * np.exp(-np.maximum(0, tt - bar) / 0.5)
        for f in chords[k % 4]:
            for det, pan in ((0.997, 0.3), (1.003, 0.7)):
                s = np.sin(2 * np.pi * f * det * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * det * tt)
                out[a:b, 0] += s * env * (1 - pan); out[a:b, 1] += s * env * pan
    out /= np.abs(out).max() + 1e-9
    import wave
    raw = os.path.splitext(path)[0] + "_raw.wav"
    with wave.open(raw, "wb") as w_:
        w_.setnchannels(2); w_.setsampwidth(2); w_.setframerate(sr)
        w_.writeframes((out[:int(dur * sr)] * 0.6 * 32767).astype("<i2").tobytes())
    run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
         "lowpass=f=1800,aecho=0.8:0.7:120|240:0.35|0.25,afade=t=in:d=1.5,afade=t=out:st=%.2f:d=2" % max(0, dur - 2),
         path])


def build(a, preview_t=None):
    for p in (a.before, a.after):
        if not os.path.isfile(p):
            die("нет файла: %s" % p)
    work = os.path.join(os.getcwd(), ".montazh", "_doposle_" + os.path.splitext(os.path.basename(a.after))[0])
    os.makedirs(work, exist_ok=True)
    labels = [x.strip() for x in a.labels.split(",")]
    bgp, mA, mB = (os.path.join(work, x) for x in ("bg.png", "mask_a.png", "mask_b.png"))
    background(labels, bgp, a.cta, (a.corner_left, a.corner_right))
    rounded_mask(AFTER["w"], AFTER["h"], AFTER["r"], mA)
    rounded_mask(BEFORE["w"], BEFORE["h"], BEFORE["r"], mB)
    dur = duration(a.after)
    segs = find_segments(a.before, a.after)
    fl = []
    if segs:
        print("синхронизация: «До» режется по %d кускам, как «После»" % len(segs))
        parts = []
        for i, (s, e) in enumerate(segs):
            fl.append("[1:v]trim=%.4f:%.4f,setpts=PTS-STARTPTS[s%d]" % (s, e, i)); parts.append("[s%d]" % i)
        fl.append("".join(parts) + "concat=n=%d:v=1:a=0[braw]" % len(parts))
    else:
        print("синхронизация: кусков нет — «До» идёт с начала как есть")
        fl.append("[1:v]setpts=PTS-STARTPTS[braw]")
    fl.append("[braw]%s[bv];[bv][4:v]alphamerge[bc]" % card_chain("b", BEFORE["w"], BEFORE["h"]))
    fl.append("[2:v]%s[av];[av][3:v]alphamerge[ac]" % card_chain("a", AFTER["w"], AFTER["h"]))
    fl.append("[0:v][bc]overlay=%d:%d:eof_action=repeat[t1];[t1][ac]overlay=%d:%d:eof_action=repeat,format=yuv420p[vout]"
              % (BEFORE["x"], BEFORE["y"], AFTER["x"], AFTER["y"]))
    inputs = ["-loop", "1", "-framerate", str(FPS), "-t", "%.3f" % dur, "-i", bgp,
              "-i", a.before, "-i", a.after, "-loop", "1", "-i", mA, "-loop", "1", "-i", mB]
    if preview_t is not None:
        out = os.path.join(work, "frame.png")
        run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(fl), "-map", "[vout]",
             "-ss", "%.2f" % preview_t, "-frames:v", "1", out])
        return out, work
    # звук: из «После» + музыка
    amap = ["-map", "2:a"]
    music = a.music
    if music and music != "none":
        mpath = os.path.join(work, "pad.wav") if music == "pad" else music
        if music == "pad":
            make_pad(mpath, dur)
        elif not os.path.isfile(mpath):
            die("нет файла музыки: %s" % mpath)
        inputs += ["-stream_loop", "-1", "-i", mpath]
        fl.append("[5:a]atrim=0:%.3f,aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=%.1f:TP=-8,"
                  "afade=t=in:d=0.8,afade=t=out:st=%.3f:d=1.5[m];[2:a]aresample=48000,asplit=2[v1][v2];"
                  "[m][v2]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=350[md];"
                  "[v1][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:level=false[aout]"
                  % (dur, -14 + a.music_db, max(0, dur - 1.5)))
        amap = ["-map", "[aout]"]
    script = os.path.join(work, "filter.txt")
    open(script, "w").write(";\n".join(fl))
    stem = os.path.splitext(os.path.basename(a.after))[0] + "_допосле"
    out = next_version(os.path.join(os.getcwd(), "Готовые"), stem, ".mp4")
    vbr = min(16000, max(2500, int(a.max_mb * 8 * 1024 * 0.93 / dur - 200)))
    print("рендер: %.1f с → %s" % (dur, os.path.basename(out)))
    run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex_script", script, "-map", "[vout]"] + amap +
        ["-t", "%.3f" % dur, "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "%dk" % vbr,
         "-bufsize", "%dk" % (2 * vbr), "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", out])
    ln = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-af", "ebur128=peak=true", "-f", "null", "-"],
                        stderr=subprocess.PIPE, text=True).stderr
    li = re.findall(r"I:\s+(-?[\d.]+) LUFS", ln); tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", ln)
    print("ГОТОВО: %s — %.1f с, %.1f МБ, громкость %s LUFS, пик %s dBFS"
          % (out, dur, os.path.getsize(out) / 1048576.0, li[-1] if li else "?", tp[-1] if tp else "?"))
    return out, work


def cmd_sketch(a):
    from PIL import Image, ImageDraw, ImageFont
    dur = duration(a.after)
    ts = [min(dur - 0.2, x) for x in (1.0, dur * 0.35, dur * 0.7)]
    tiles = []
    for t in ts:
        p, work = build(a, preview_t=t)
        im = Image.open(p).convert("RGB").resize((540, 960), Image.LANCZOS)
        ImageDraw.Draw(im).text((12, 10), "%.1f с" % t, font=font(F_PILL, 26), fill=(255, 255, 0))
        tiles.append(im)
    sheet = Image.new("RGB", (540 * 3 + 20, 960), (40, 40, 40))
    for i, im in enumerate(tiles):
        sheet.paste(im, (i * 550, 0))
    os.makedirs("Эскизы", exist_ok=True)
    out = os.path.join("Эскизы", os.path.splitext(os.path.basename(a.after))[0] + "_допосле_эскиз.jpg")
    sheet.save(out, quality=90)
    print("эскиз: %s" % os.path.abspath(out))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    for n in ("sketch", "render"):
        p = sp.add_parser(n); p.add_argument("before"); p.add_argument("after")
        p.add_argument("--labels", default="До,После")
        p.add_argument("--cta", default="осындай монтаж үйренгің|келсе [МОНТАЖ] сөзін жаз")
        p.add_argument("--corner-left", default=""); p.add_argument("--corner-right", default="")
        p.add_argument("--music", default="none"); p.add_argument("--music-db", type=float, default=-24)
        p.add_argument("--max-mb", type=float, default=90)
    a = ap.parse_args()
    cmd_sketch(a) if a.cmd == "sketch" else build(a)


if __name__ == "__main__":
    try:
        import PIL  # noqa
        import numpy  # noqa
    except ImportError:
        alt = "/opt/mzpro/bin/python" if os.path.isfile("/opt/mzpro/bin/python") else os.path.expanduser("~/.mzpro/bin/python")
        if os.path.isfile(alt) and os.path.realpath(alt) != os.path.realpath(sys.executable):
            os.execv(alt, [alt] + sys.argv)
        die("нет пакетов: запусти `python3 .claude/skills/montazh-pro/scripts/pro.py setup`")
    main()
