#!/usr/bin/env python3
"""대본 JSON → 세로 쇼츠 mp4 (1080x1920, 30fps).

사용:
  .venv/bin/python .claude/skills/shorts-render/scripts/render_short.py \
      _workspace/03_verify/script.json _workspace/03_verify/render [--voice "Suhyun (Enhanced)"] [--rate 190]

문장마다: macOS say로 음성 → 글자 카드 PNG(Pillow) → ffmpeg 클립. 마지막에 클립을 이어 붙인다.
이 ffmpeg에는 drawtext/subtitles 필터가 없으므로 자막은 카드 이미지에 직접 그린다.
결과: <out>/short.mp4, <out>/render_report.json, <out>/cards/*.png
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
FACE = {"regular": 0, "medium": 2, "bold": 6, "heavy": 16}
BG_TOP, BG_BOTTOM = (14, 18, 38), (32, 22, 70)
ACCENT = (0, 214, 170)
WHITE, MUTED = (245, 247, 250), (160, 168, 190)
GAP_SEC = 0.25          # 문장 사이 쉼
MAX_SEC = 60.0          # 쇼츠 상한


def font(size, weight="bold"):
    return ImageFont.truetype(FONT, size, index=FACE[weight])


def wrap(draw, text, fnt, width):
    """한국어는 공백이 적어 글자 단위로 줄바꿈하되, 가능하면 공백에서 끊는다."""
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=fnt) <= width:
                cur += ch
                continue
            cut = cur.rfind(" ")
            if cut > len(cur) * 0.5:
                lines.append(cur[:cut])
                cur = cur[cut + 1:] + ch
            else:
                lines.append(cur)
                cur = ch
        lines.append(cur)
    return [l.strip() for l in lines if l.strip()]


def draw_block(draw, lines, fnt, y, fill, line_gap=1.25, center=True, x0=90):
    for line in lines:
        w = draw.textlength(line, font=fnt)
        x = (W - w) / 2 if center else x0
        draw.text((x, y), line, font=fnt, fill=fill)
        y += int(fnt.size * line_gap)
    return y


def fit(draw, text, width, max_lines, sizes, weight="heavy"):
    for s in sizes:
        f = font(s, weight)
        lines = wrap(draw, text, f, width)
        if len(lines) <= max_lines:
            return f, lines
    f = font(sizes[-1], weight)
    return f, wrap(draw, text, f, width)[:max_lines]


def background():
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3))
        for x in range(W):
            px[x, y] = c
    return img


BG = None


def card(script, scene, idx, total, caption, path):
    global BG
    if BG is None:
        BG = background()
    img = BG.copy()
    d = ImageDraw.Draw(img)

    # 상단: 진행 막대 + 채널 라벨
    seg = (W - 120) / total
    for i in range(total):
        d.rounded_rectangle([60 + i * seg + 4, 70, 60 + (i + 1) * seg - 4, 80], 5,
                            fill=ACCENT if i <= idx else (70, 76, 100))
    d.text((60, 110), script.get("channel", "오늘의 IT 뉴스"), font=font(40, "bold"), fill=ACCENT)
    d.text((60, 165), script.get("date", ""), font=font(34, "medium"), fill=MUTED)

    # 가운데: 장면 시각 요소
    v = scene.get("visual", {}) or {}
    kind = v.get("type", "text")
    top = 420
    if kind == "number":
        f, lines = fit(d, v.get("value", ""), W - 160, 2, [190, 160, 130, 110])
        y = draw_block(d, lines, f, top, ACCENT, 1.1)
        f2, l2 = fit(d, v.get("label", ""), W - 180, 3, [58, 50, 44], "bold")
        draw_block(d, l2, f2, y + 30, WHITE)
    elif kind == "term":
        f, lines = fit(d, v.get("term", ""), W - 160, 2, [110, 92, 78])
        y = draw_block(d, lines, f, top, ACCENT, 1.15)
        d.rounded_rectangle([140, y + 20, W - 140, y + 26], 3, fill=(70, 76, 100))
        f2, l2 = fit(d, v.get("definition", ""), W - 200, 5, [54, 48, 42], "medium")
        draw_block(d, l2, f2, y + 70, WHITE)
    elif kind == "title":
        f, lines = fit(d, v.get("headline", scene.get("narration", "")), W - 140, 4, [104, 92, 80, 70])
        draw_block(d, lines, f, top, WHITE, 1.22)
    else:  # text / bullets
        items = v.get("bullets") or [v.get("text", "")]
        y = top
        for it in items[:4]:
            f, lines = fit(d, it, W - 230, 3, [62, 54, 48], "bold")
            d.ellipse([90, y + f.size // 2 - 12, 114, y + f.size // 2 + 12], fill=ACCENT)
            y = draw_block(d, lines, f, y, WHITE, 1.28, center=False, x0=150) + 40

    # 하단: 자막 상자 (현재 문장)
    f, lines = fit(d, caption, W - 200, 3, [56, 50, 45], "bold")
    box_h = int(len(lines) * f.size * 1.3) + 70
    y0 = H - 330 - box_h
    d.rounded_rectangle([60, y0, W - 60, y0 + box_h], 28, fill=(0, 0, 0))
    draw_block(d, lines, f, y0 + 35, WHITE, 1.3)

    # 맨 아래: 출처
    src = " · ".join(s.get("outlet", "") for s in script.get("sources", []) if s.get("outlet"))
    if src:
        d.text((60, H - 200), f"출처: {src}", font=font(32, "medium"), fill=MUTED)
    d.text((60, H - 150), "AI 음성 · 기사 요약", font=font(28, "regular"), fill=MUTED)
    img.save(path)


def sentences(text):
    parts = re.split(r"(?<=[.!?。])\s+", text.strip())
    return [p for p in (s.strip() for s in parts) if p]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"명령 실패: {' '.join(cmd[:3])} …\n{r.stderr[-800:]}")
    return r.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("out")
    ap.add_argument("--voice", default="Suhyun (Enhanced)")
    ap.add_argument("--rate", type=int, default=190, help="say 말하기 속도(분당 단어)")
    a = ap.parse_args()

    for tool in ("say", "ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} 없음")
    script = json.loads(Path(a.script).read_text(encoding="utf-8"))
    scenes = script["scenes"]
    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    (out / "cards").mkdir(parents=True)
    (out / "audio").mkdir()
    (out / "clips").mkdir()

    clips, segs = [], []
    n = 0
    for si, sc in enumerate(scenes):
        for sent in sentences(sc["narration"]):
            n += 1
            aud = out / "audio" / f"{n:03d}.aiff"
            run(["say", "-v", a.voice, "-r", str(a.rate), "-o", str(aud), sent])
            dur = duration(aud) + GAP_SEC
            png = out / "cards" / f"{n:03d}.png"
            card(script, sc, si, len(scenes), sent, png)
            clip = out / "clips" / f"{n:03d}.mp4"
            run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", str(png), "-i", str(aud),
                 "-af", f"apad=pad_dur={GAP_SEC}", "-t", f"{dur:.3f}",
                 "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", str(FPS),
                 "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", str(clip)])
            clips.append(clip)
            segs.append({"n": n, "scene": sc.get("id", si + 1), "text": sent, "sec": round(dur, 2)})

    lst = out / "clips.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips), encoding="utf-8")
    final = out / "short.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
         "-movflags", "+faststart", str(final)])

    info = json.loads(run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,codec_name",
                           "-show_entries", "format=duration", "-of", "json", str(final)]))
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    total = float(info["format"]["duration"])
    report = {
        "output": str(final), "duration_sec": round(total, 2), "width": v["width"], "height": v["height"],
        "has_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
        "voice": a.voice, "rate": a.rate, "segments": segs,
        "checks": {
            "under_60s": total <= MAX_SEC,
            "vertical_1080x1920": (v["width"], v["height"]) == (W, H),
            "audio_present": any(s["codec_type"] == "audio" for s in info["streams"]),
        },
    }
    (out / "render_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("output", "duration_sec", "checks")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
