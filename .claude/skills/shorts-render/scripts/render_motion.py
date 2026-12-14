#!/usr/bin/env python3
"""대본 JSON → 모션 세로 쇼츠 mp4 (1080x1920, 30fps) — 렌더러 v2.

사용:
  .venv/bin/python .claude/skills/shorts-render/scripts/render_motion.py \
      _workspace/03_verify/script.json _workspace/03_verify/render \
      [--voice "Suhyun (Enhanced)"] [--rate 190] [--no-music]

v1(render_short.py, 정지 카드 넘김) 대비:
- 프레임 단위로 직접 그린다(Pillow → ffmpeg rawvideo 파이프). 이 ffmpeg에 drawtext가 없어도 된다.
- 배경이 천천히 흐르고, 장면 요소가 순서대로 떠오르며, 숫자는 카운트업, 자막은 말하는 위치까지 밝아진다.
- 직접 합성한 저작권 없는 배경음(음성 나올 때 자동으로 줄어듦), 라우드니스 -14 LUFS 정규화.
결과: <out>/short.mp4, <out>/render_report.json, <out>/cards/scene*.png(장면별 대표 프레임), <out>/poster.png
"""
import argparse
import array
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
SR = 44100
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
FACE = {"regular": 0, "medium": 2, "bold": 6, "heavy": 16}
BG_TOP, BG_BOTTOM = (9, 12, 30), (30, 16, 62)
ACCENT = (0, 222, 178)
ACCENT2 = (255, 96, 168)
VIOLET = (124, 92, 255)
WHITE = (246, 248, 252)
MUTED = (158, 166, 196)
DIM = (112, 120, 156)

LEAD, GAP_IN, GAP_SCENE, TAIL = 0.15, 0.22, 0.45, 1.0   # 초
ENTER = 0.45      # 요소 등장 시간
EXIT = 0.2        # 장면 끝 사라짐
MAX_SEC = 60.0
ZONE = (330, 1170)          # 장면 시각 요소 세로 영역
CAP_BOTTOM = 1530           # 자막 상자 아래 끝(쇼츠 UI 하단 가림 영역 위)
TEXT_W = 900


# ---------- 기본 도구 ----------
def font(size, weight="bold"):
    return ImageFont.truetype(FONT, size, index=FACE[weight])


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


_MEASURE = ImageDraw.Draw(Image.new("L", (1, 1)))


def tlen(text, fnt):
    return _MEASURE.textlength(text, font=fnt)


def wrap(text, fnt, width):
    """어절(공백) 단위 줄바꿈. 한 어절이 폭보다 길 때만 글자 단위로 자른다."""
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split():
            cand = (cur + " " + word).strip()
            if tlen(cand, fnt) <= width:
                cur = cand
                continue
            if cur:
                lines.append(cur)
            cur = ""
            while tlen(word, fnt) > width:      # 너무 긴 어절
                k = len(word)
                while k > 1 and tlen(word[:k], fnt) > width:
                    k -= 1
                lines.append(word[:k])
                word = word[k:]
            cur = word
        if cur:
            lines.append(cur)
    return lines


def balance(text, fnt, width, lines):
    """줄 수는 그대로 두고 폭을 줄여 줄 길이를 고르게(마지막 줄에 한두 글자만 남는 것 방지)."""
    n = len(lines)
    if n < 2:
        return lines
    longest = max((tlen(w, fnt) for w in str(text).split()), default=0)
    if longest >= width:
        return lines
    lo, hi = max(int(width * 0.45), int(longest) - 1), int(width)
    while hi - lo > 8:
        mid = (lo + hi) // 2
        if len(wrap(text, fnt, mid)) <= n:
            hi = mid
        else:
            lo = mid
    return wrap(text, fnt, hi)


def fit(text, width, max_lines, sizes, weight="heavy", prefer_one=False):
    if prefer_one:   # 큰 숫자: 글자를 줄여서라도 한 줄을 먼저 시도
        for s in sizes + [int(sizes[-1] * 0.9), int(sizes[-1] * 0.8)]:
            f = font(s, weight)
            if len(wrap(text, f, width)) == 1:
                return f, wrap(text, f, width)
    for s in sizes:
        f = font(s, weight)
        lines = wrap(text, f, width)
        if len(lines) <= max_lines:
            return f, balance(text, f, width, lines)
    f = font(sizes[-1], weight)
    return f, wrap(text, f, width)[:max_lines]


class Sprite:
    """RGBA 이미지 + 투명도 단계 캐시(20단계)."""

    def __init__(self, img, meta=None):
        self.img = img
        self.meta = meta or {}
        self._c = {}

    @property
    def size(self):
        return self.img.size

    def at(self, op):
        k = round(clamp(op) * 20)
        if k >= 20:
            return self.img
        if k not in self._c:
            im = self.img.copy()
            im.putalpha(im.getchannel("A").point(lambda v, k=k: v * k // 20))
            self._c[k] = im
        return self._c[k]


def text_sprite(lines, fnt, fill, line_gap=1.22, align="center", shadow=True, glow=None, runs=None, pad=28):
    """여러 줄 글자 → 그림자/발광이 들어간 RGBA 스프라이트.
    runs: 줄마다 [(문자열, 색), …] — 강조 색칠용."""
    lh = int(fnt.size * line_gap)
    widths = [tlen(l, fnt) for l in lines]
    inner_w = int(max(widths) if widths else 1)
    w = inner_w + pad * 2
    h = lh * max(1, len(lines)) + int(fnt.size * 0.3) + pad * 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    offs = []
    y = pad
    for i, l in enumerate(lines):
        x = pad + ((inner_w - widths[i]) / 2 if align == "center" else 0)
        offs.append((x, y))
        for txt, col in (runs[i] if runs else [(l, fill)]):
            dr.text((x, y), txt, font=fnt, fill=col)
            x += tlen(txt, fnt)
        y += lh
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    a = layer.getchannel("A")
    if glow:
        g = Image.new("RGBA", (w, h), glow + (0,))
        g.putalpha(a.filter(ImageFilter.GaussianBlur(max(8, fnt.size // 7))).point(lambda v: int(v * 0.75)))
        out.alpha_composite(g)
    if shadow:
        s = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        s.putalpha(a.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.55)))
        out.alpha_composite(s, (0, 5))
    out.alpha_composite(layer)
    return Sprite(out, {"offs": offs, "lh": lh, "pad": pad, "widths": widths, "font": fnt, "lines": lines})


def chip(text, color=ACCENT):
    f = font(34, "bold")
    tw = int(tlen(text, f))
    w, h = tw + 56, 62
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 31, fill=color + (40,), outline=color + (255,), width=2)
    d.text((28, 10), text, font=f, fill=color)
    return Sprite(im)


def panel(w, h, radius=30, fill=(10, 12, 30, 205), bar=None):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius, fill=fill)
    if bar:
        d.rounded_rectangle([0, 0, 10, h - 1], 5, fill=bar + (255,))
    return Sprite(im)


# ---------- 배경 ----------
def make_background():
    bw, bh = W + 240, H + 360
    grad = Image.new("RGB", (1, 256))
    for y in range(256):
        t = y / 255
        grad.putpixel((0, y), tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3)))
    bg = grad.resize((bw, bh), Image.Resampling.BICUBIC)
    s = 8
    glow = Image.new("RGB", (bw // s, bh // s), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    for cx, cy, r, col, a in [(0.18, 0.16, 0.34, ACCENT, 0.30), (0.88, 0.42, 0.42, VIOLET, 0.42),
                              (0.25, 0.86, 0.40, ACCENT2, 0.22), (0.7, 0.95, 0.3, VIOLET, 0.25)]:
        R = r * bw / s
        c = tuple(int(v * a) for v in col)
        g.ellipse([cx * bw / s - R, cy * bh / s - R, cx * bw / s + R, cy * bh / s + R], fill=c)
    glow = glow.filter(ImageFilter.GaussianBlur(bw / s * 0.11)).resize((bw, bh), Image.Resampling.BICUBIC)
    bg = ImageChops.add(bg, glow)
    dots = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for y in range(30, bh, 64):
        for x in range(30, bw, 64):
            dd.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, 22))
    bg = bg.convert("RGBA")
    bg.alpha_composite(dots)
    # 비네팅
    vig = Image.new("L", (bw // s, bh // s), 0)
    ImageDraw.Draw(vig).ellipse([-bw / s * 0.25, -bh / s * 0.12, bw / s * 1.25, bh / s * 1.12], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(bw / s * 0.12)).resize((bw, bh), Image.Resampling.BICUBIC)
    dark = Image.new("RGBA", (bw, bh), (0, 0, 0, 255))
    dark.putalpha(ImageChops.invert(vig).point(lambda v: int(v * 0.55)))
    bg.alpha_composite(dark)
    return bg.convert("RGB")


def header(script):
    im = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(32, "heavy")
    label = script.get("badge", "AI NEWS")
    tw = int(tlen(label, f))
    d.rounded_rectangle([60, 96, 60 + tw + 44, 150], 12, fill=ACCENT)
    d.text((82, 103), label, font=f, fill=(6, 20, 24))
    d.text((60 + tw + 66, 101), script.get("channel", "오늘의 AI 뉴스"), font=font(38, "bold"), fill=WHITE)
    fd = font(32, "medium")
    date = script.get("date", "")
    d.text((W - 60 - tlen(date, fd), 106), date, font=fd, fill=MUTED)
    return Sprite(im)


def footer(script):
    im = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    src = " · ".join(s.get("outlet", "") for s in script.get("sources", []) if s.get("outlet"))
    f = font(30, "medium")
    txt = (f"출처: {src}   |   " if src else "") + "AI 음성 · 기사 요약"
    d.text(((W - tlen(txt, f)) / 2, 30), txt, font=f, fill=MUTED)
    return Sprite(im)


# ---------- 장면 구성 ----------
NUM_RE = re.compile(r"^(\D*?)(\d[\d,]*(?:\.\d+)?)(.*)$")


def highlight_runs(lines, hl, base, col):
    runs = []
    for l in lines:
        if hl and hl in l:
            i = l.index(hl)
            runs.append([(l[:i], base), (hl, col), (l[i + len(hl):], base)])
        elif hl and l in hl:
            runs.append([(l, col)])
        else:
            runs.append([(l, base)])
    return runs


def build_scene(scene, first):
    """장면 → [(sprite, x, y, delay, kind)] 와 카운트업 정보."""
    v = scene.get("visual", {}) or {}
    kind = v.get("type", "text")
    items = []          # (sprite, delay, gap_after, kind)
    count = None
    default_kicker = {"title": "오늘의 AI 뉴스", "number": "핵심 숫자", "term": "용어 풀이", "text": "핵심 정리"}
    kick = v.get("kicker", default_kicker.get(kind, ""))
    if kick:
        items.append((chip(kick, ACCENT2 if kind == "title" else ACCENT), 0.0, 26, "chip"))

    if kind == "title":
        f, lines = fit(v.get("headline", scene.get("narration", "")), TEXT_W, 4, [118, 104, 92, 80])
        runs = highlight_runs(lines, v.get("highlight"), WHITE, ACCENT)
        for i, l in enumerate(lines):
            sp = text_sprite([l], f, WHITE, runs=[runs[i]], line_gap=1.12)
            items.append((sp, 0.08 + 0.11 * i, -46, "line"))
        if v.get("sub"):
            f2, l2 = fit(v["sub"], TEXT_W - 40, 2, [48, 42], "medium")
            items.append((text_sprite(l2, f2, MUTED), 0.08 + 0.11 * len(lines) + 0.1, 0, "sub"))
    elif kind == "number":
        value = v.get("value", "")
        f, lines = fit(value, TEXT_W, 2, [210, 180, 150, 124], prefer_one=True)
        sp = text_sprite(lines, f, ACCENT, glow=ACCENT, line_gap=1.08)
        m = NUM_RE.match(value) if len(lines) == 1 else None
        if m and not re.search(r"\d", m.group(3)):   # "1조 2500억"처럼 숫자가 둘이면 카운트업하지 않음
            count = {"pre": m.group(1), "num": m.group(2), "post": m.group(3), "font": f, "index": len(items)}
        items.append((sp, 0.05, 6, "value"))
        bar = Image.new("RGBA", (520, 14), (0, 0, 0, 0))
        ImageDraw.Draw(bar).rounded_rectangle([0, 0, 519, 13], 7, fill=ACCENT2)
        items.append((Sprite(bar), 0.25, 30, "bar"))
        f2, l2 = fit(v.get("label", ""), TEXT_W - 40, 3, [58, 52, 46], "bold")
        items.append((text_sprite(l2, f2, WHITE), 0.3, 0, "label"))
    elif kind == "term":
        f, lines = fit(v.get("term", ""), TEXT_W, 2, [120, 100, 84])
        items.append((text_sprite(lines, f, ACCENT, glow=ACCENT), 0.05, 16, "term"))
        f2, l2 = fit(v.get("definition", ""), TEXT_W - 120, 5, [54, 48, 44], "medium")
        tsp = text_sprite(l2, f2, WHITE, shadow=False)
        pw, ph = tsp.size[0] + 60, tsp.size[1] + 30
        box = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        box.alpha_composite(panel(pw, ph, 28, (255, 255, 255, 20), ACCENT).img)
        box.alpha_composite(tsp.img, (30, 15))
        items.append((Sprite(box), 0.3, 0, "def"))
    else:
        bullets = v.get("bullets") or [v.get("text", "")]
        for i, b in enumerate(bullets[:4]):
            f, l = fit(b, TEXT_W - 130, 2, [56, 50, 46], "bold")
            tsp = text_sprite(l, f, WHITE, align="left", shadow=False, pad=0)
            pw, ph = TEXT_W, tsp.size[1] + 56
            box = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
            box.alpha_composite(panel(pw, ph, 26, (255, 255, 255, 22), ACCENT if i % 2 == 0 else VIOLET).img)
            nf = font(40, "heavy")
            ImageDraw.Draw(box).text((38, (ph - 46) // 2), f"{i + 1:02d}", font=nf, fill=ACCENT)
            box.alpha_composite(tsp.img, (118, 28))
            items.append((Sprite(box), 0.1 + 0.2 * i, 22, "bullet"))

    total_h = sum(sp.size[1] + gap for sp, _, gap, _ in items) - (items[-1][2] if items else 0)
    y = ZONE[0] + max(0, (ZONE[1] - ZONE[0] - total_h) // 2)
    placed = []
    for sp, delay, gap, k in items:
        x = (W - sp.size[0]) // 2
        placed.append({"sp": sp, "x": x, "y": y, "delay": delay * (0.6 if first else 1), "kind": k})
        y += sp.size[1] + gap
    return placed, count


def count_sprite(count, p, cache):
    num = count["num"]
    dec = len(num.split(".")[1]) if "." in num else 0
    target = float(num.replace(",", ""))
    val = target * ease_out(p)
    s = f"{val:,.{dec}f}" if "," in num else f"{val:.{dec}f}"
    txt = count["pre"] + s + count["post"]
    if txt not in cache:
        cache[txt] = text_sprite([txt], count["font"], ACCENT, glow=ACCENT, line_gap=1.08)
    return cache[txt]


def caption_sprites(text):
    f, lines = fit(text, 820, 3, [58, 52, 47], "bold")
    bright = text_sprite(lines, f, WHITE, line_gap=1.3, shadow=False, pad=0)
    dim = text_sprite(lines, f, DIM, line_gap=1.3, shadow=False, pad=0)
    pw, ph = 940, bright.size[1] + 64
    return {"bright": bright, "dim": dim, "panel": panel(pw, ph, 30, (8, 10, 26, 214)),
            "pw": pw, "ph": ph, "lines": lines, "font": f}


# ---------- 오디오 ----------
def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f"명령 실패: {' '.join(cmd[:3])} …\n{r.stderr[-800:]}")
    return r.stdout


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        a = array.array("h")
        a.frombytes(w.readframes(w.getnframes()))
        return a


def write_wav(path, samples, sr):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(samples.tobytes())


def make_music(path, seconds, sr=22050, bpm=96):
    """저작권 없는 배경음: Am–F–C–G 패드 + 베이스 + 8분 아르페지오(표준 라이브러리 합성)."""
    beat = 60 / bpm
    bar = beat * 4
    hz = lambda n: 440 * 2 ** ((n - 69) / 12)
    prog = [(45, [57, 60, 64]), (41, [57, 60, 65]), (48, [55, 60, 64]), (43, [55, 59, 62])]
    pattern = [0, 1, 2, 1, 0, 2, 1, 2]
    tau = 2 * math.pi
    out = array.array("h")
    n = int(seconds * sr)
    for i in range(n):
        t = i / sr
        bi = int(t // bar)
        tb = t - bi * bar
        root, ch = prog[bi % 4]
        env = min(1.0, tb / 0.35) * min(1.0, (bar - tb) / 0.12)
        pad = 0.0
        for m in ch:
            f = hz(m)
            pad += math.sin(tau * f * t) * 0.10 + math.sin(tau * f * 1.003 * t) * 0.06
        pad *= env
        tq = tb % beat
        bass = math.sin(tau * hz(root) * t) * 0.30 * math.exp(-3.5 * tq) * min(1.0, tq / 0.01)
        e = beat / 2
        k = int(tb // e)
        te = tb - k * e
        note = ch[pattern[k % 8]] + 12
        arp = math.sin(tau * hz(note) * t) * 0.10 * math.exp(-6 * te) * min(1.0, te / 0.004)
        out.append(int(clamp((pad + bass + arp) * 0.75, -1, 1) * 32767))
    write_wav(path, out, sr)


# ---------- 메인 ----------
def sentences(text):
    parts = re.split(r"(?<=[.!?。])\s+", text.strip())
    return [p for p in (s.strip() for s in parts) if p]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("out")
    ap.add_argument("--voice", default="Suhyun (Enhanced)")
    ap.add_argument("--rate", type=int, default=190)
    ap.add_argument("--no-music", action="store_true")
    default_bg = Path(__file__).resolve().parent.parent / "assets" / "bg-tech.gif"
    ap.add_argument("--bg-video", default=str(default_bg) if default_bg.exists() else None,
                    help="배경으로 반복 재생할 영상/GIF (기본: assets/bg-tech.gif)")
    ap.add_argument("--no-bg-video", action="store_true", help="배경 영상 대신 그라데이션 배경")
    ap.add_argument("--bg-dim", type=float, default=0.4, help="배경 영상 어둡게(0~1)")
    ap.add_argument("--bg-blur", type=float, default=34, help="배경 영상 흐림(sigma). 배경 속 글자·가짜 수치를 지운다")
    a = ap.parse_args()
    for tool in ("say", "ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} 없음")

    script = json.loads(Path(a.script).read_text(encoding="utf-8"))
    scenes = script["scenes"]
    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    (out / "audio").mkdir(parents=True)
    (out / "cards").mkdir()

    # 1) 음성과 시간표
    voice = array.array("h", bytes(int(LEAD * SR) * 2))
    segs, scene_start = [], []
    n = 0
    for si, sc in enumerate(scenes):
        if si > 0:
            voice.extend(array.array("h", bytes(int((GAP_SCENE - GAP_IN) * SR) * 2)))
        scene_start.append(len(voice) / SR)
        for sent in sentences(sc["narration"]):
            n += 1
            aiff, wav = out / "audio" / f"{n:03d}.aiff", out / "audio" / f"{n:03d}.wav"
            run(["say", "-v", a.voice, "-r", str(a.rate), "-o", str(aiff), sent])
            run(["ffmpeg", "-y", "-v", "error", "-i", str(aiff), "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", str(wav)])
            pcm = read_wav(wav)
            start = len(voice) / SR
            voice.extend(pcm)
            segs.append({"n": n, "scene": si, "text": sent, "start": round(start, 3), "dur": round(len(pcm) / SR, 3)})
            voice.extend(array.array("h", bytes(int(GAP_IN * SR) * 2)))
    voice.extend(array.array("h", bytes(int((TAIL - GAP_IN) * SR) * 2)))
    total = len(voice) / SR
    write_wav(out / "audio" / "voice.wav", voice, SR)
    scene_end = scene_start[1:] + [total]

    mix = out / "audio" / "mix.wav"
    if a.no_music:
        run(["ffmpeg", "-y", "-v", "error", "-i", str(out / "audio" / "voice.wav"),
             "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2", str(mix)])
    else:
        make_music(out / "audio" / "music.wav", total + 0.5)
        fc = (f"[1:a]aresample={SR},volume=0.30,afade=t=in:d=0.8,afade=t=out:st={total - 1.6:.2f}:d=1.6[m];"
              "[0:a]asplit=2[v][sc];"
              "[m][sc]sidechaincompress=threshold=0.015:ratio=6:attack=20:release=400[md];"
              "[v][md]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[o]")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(out / "audio" / "voice.wav"), "-i", str(out / "audio" / "music.wav"),
             "-filter_complex", fc, "-map", "[o]", "-ar", str(SR), "-ac", "2", str(mix)])

    # 2) 정적 요소 준비
    bg = make_background()
    bgv = []
    if a.bg_video and not a.no_bg_video:
        fdir = out / "bgframes"
        fdir.mkdir()
        run(["ffmpeg", "-y", "-v", "error", "-i", a.bg_video, "-vf",
             f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}"
             + (f",gblur=sigma={a.bg_blur}" if a.bg_blur else ""), str(fdir / "%04d.png")])
        dark = Image.new("RGB", (W, H), (0, 0, 0))
        bgv = [Image.blend(Image.open(f).convert("RGB"), dark, a.bg_dim) for f in sorted(fdir.glob("*.png"))]
        bgv_fps = float(eval(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                                  "-of", "csv=p=0", a.bg_video]).strip()))
    head, foot = header(script), footer(script)
    built = [build_scene(sc, i == 0) for i, sc in enumerate(scenes)]
    caps = [caption_sprites(s["text"]) for s in segs]
    ccache = {}

    # 진행 막대: 장면 길이에 비례한 구간
    bars, x = [], 60.0
    span = W - 120 - 8 * (len(scenes) - 1)
    for si in range(len(scenes)):
        w = span * (scene_end[si] - scene_start[si]) / total
        bars.append((x, x + w))
        x += w + 8

    # 3) 프레임 렌더 → ffmpeg
    final = out / "short.mp4"
    nframes = int(math.ceil(total * FPS))
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-i", str(mix), "-map", "0:v", "-map", "1:a",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)],
        stdin=subprocess.PIPE, stderr=open(out / "ffmpeg.log", "w"))
    keyframes = {int((scene_start[i] + min(1.4, (scene_end[i] - scene_start[i]) * 0.6)) * FPS): i for i in range(len(scenes))}
    seg_i = 0
    for fi in range(nframes):
        t = fi / FPS
        bx = 120 + 110 * math.sin(2 * math.pi * t / 23)
        by = 180 + 160 * math.sin(2 * math.pi * t / 31 + 1.0)
        if bgv:
            frame = bgv[int(t * bgv_fps) % len(bgv)].copy()
        else:
            frame = bg.crop((int(bx), int(by), int(bx) + W, int(by) + H))
        d = ImageDraw.Draw(frame)

        # 진행 막대
        for si, (x0, x1) in enumerate(bars):
            d.rounded_rectangle([x0, 56, x1, 64], 4, fill=(58, 62, 96))
            p = clamp((t - scene_start[si]) / (scene_end[si] - scene_start[si]))
            if p > 0:
                d.rounded_rectangle([x0, 56, x0 + max(8, (x1 - x0) * p), 64], 4, fill=ACCENT)
        frame.paste(head.img, (0, 0), head.img)

        # 현재 장면
        si = max(i for i in range(len(scenes)) if scene_start[i] <= t + 1e-6) if t >= scene_start[0] else 0
        ts = t - scene_start[si]
        exit_k = 1.0
        if si < len(scenes) - 1:
            exit_k = clamp((scene_end[si] - t) / EXIT)
        placed, count = built[si]
        enter_d = ENTER * (0.6 if si == 0 else 1)
        for idx, el in enumerate(placed):
            p = ease_out((ts - el["delay"]) / enter_d)
            if p <= 0:
                continue
            op = p * exit_k
            dy = (1 - p) * 56 - ts * 5 - (1 - exit_k) * 24
            sp = el["sp"]
            if count and idx == count["index"] and ts - el["delay"] < 1.1:
                sp = count_sprite(count, (ts - el["delay"]) / 1.1, ccache)
            img = sp.at(op)
            x = (W - img.size[0]) // 2 if el["kind"] != "bar" else el["x"]
            if el["kind"] == "bar":
                bw = max(1, int(img.size[0] * p))
                img = img.crop((0, 0, bw, img.size[1]))
                x = (W - bw) // 2
            frame.paste(img, (int(x), int(el["y"] + dy)), img)

        # 자막(말하는 위치까지 밝게)
        while seg_i + 1 < len(segs) and segs[seg_i + 1]["start"] <= t:
            seg_i += 1
        sg = segs[seg_i]
        if t >= sg["start"] - 0.05:
            c = caps[seg_i]
            cop = clamp((t - sg["start"] + 0.05) / 0.14)
            py = CAP_BOTTOM - c["ph"]
            px = (W - c["pw"]) // 2
            pimg = c["panel"].at(cop)
            frame.paste(pimg, (px, py), pimg)
            br, dm = c["bright"], c["dim"]
            tx = (W - br.size[0]) // 2
            ty = py + 32
            dimg = dm.at(cop)
            frame.paste(dimg, (tx, ty), dimg)
            prog = clamp((t - sg["start"]) / max(0.1, sg["dur"] * 0.97))
            chars = [len(l.replace(" ", "")) for l in c["lines"]]
            spoken = prog * sum(chars)
            meta = br.meta
            for li, l in enumerate(c["lines"]):
                if spoken <= 0:
                    break
                k_ns = min(chars[li], spoken)
                spoken -= chars[li]
                cnt, kk = 0, 0
                for ch in l:
                    if cnt >= k_ns:
                        break
                    kk += 1
                    if ch != " ":
                        cnt += 1
                ox, oy = meta["offs"][li]
                wpx = int(ox + tlen(l[:kk], c["font"])) + 2
                band = br.img.crop((0, int(oy), wpx, int(oy + meta["lh"])))
                if cop < 1:
                    band = Sprite(band).at(cop)
                frame.paste(band, (tx, ty + int(oy)), band)

        frame.paste(foot.img, (0, CAP_BOTTOM + 20), foot.img)
        enc.stdin.write(frame.tobytes())
        if fi in keyframes:
            frame.save(out / "cards" / f"scene{keyframes[fi] + 1:02d}.png")
        if fi == int(0.9 * FPS):
            frame.save(out / "poster.png")
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("인코딩 실패: " + (out / "ffmpeg.log").read_text()[-800:])

    info = json.loads(run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
                           "-show_entries", "format=duration", "-of", "json", str(final)]))
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    dur = float(info["format"]["duration"])
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    report = {
        "renderer": "render_motion.py (v2)", "bg_video": None if (a.no_bg_video or not a.bg_video) else Path(a.bg_video).name, "output": str(final), "duration_sec": round(dur, 2),
        "width": v["width"], "height": v["height"], "has_audio": has_audio, "voice": a.voice, "rate": a.rate,
        "music": not a.no_music, "segments": segs,
        "scenes": [{"id": sc.get("id", i + 1), "start": round(scene_start[i], 2), "end": round(scene_end[i], 2)}
                   for i, sc in enumerate(scenes)],
        "checks": {"under_60s": dur <= MAX_SEC, "vertical_1080x1920": (v["width"], v["height"]) == (W, H),
                   "audio_present": has_audio},
    }
    (out / "render_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("output", "duration_sec", "checks")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
