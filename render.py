#!/usr/bin/env python3
"""渋沢栄一「過去×現在」Shorts レンダラー

使い方:
    python3 render.py quotes.json            # 全件レンダリング
    python3 render.py quotes.json 001_hashi  # 1件だけ
    python3 render.py quotes.json --stills   # 静止画プレビューのみ（音声なし）

TTS は tts() 関数だけ差し替えれば VOICEVOX 等に置き換えられる。
"""
import json, os, sys, subprocess, wave, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
SR = 48000
OUT = "out"
TMP = "tmp"

_NOTO = "/usr/share/fonts/opentype/noto"
_HERE = os.path.dirname(os.path.abspath(__file__))
_FD = os.environ.get("FONT_DIR") or os.path.join(_HERE, "fonts")
if not os.environ.get("FONT_DIR") and os.path.isdir(_NOTO):
    SERIF_B = f"{_NOTO}/NotoSerifCJK-Bold.ttc"
    SERIF_M = f"{_NOTO}/NotoSerifCJK-Medium.ttc"
    SANS_BLK = f"{_NOTO}/NotoSansCJK-Black.ttc"
    SANS_B = f"{_NOTO}/NotoSansCJK-Bold.ttc"
    SANS_M = f"{_NOTO}/NotoSansCJK-Medium.ttc"
else:
    SERIF_B = f"{_FD}/NotoSerifJP-Bold.otf"
    SERIF_M = f"{_FD}/NotoSerifJP-Medium.otf"
    SANS_BLK = f"{_FD}/NotoSansJP-Black.otf"
    SANS_B = f"{_FD}/NotoSansJP-Bold.otf"
    SANS_M = f"{_FD}/NotoSansJP-Medium.otf"

INK = (28, 26, 24)
PAPER = (243, 238, 227)
GOLD = (168, 132, 60)
GOLD_D = (128, 98, 40)
RED = (168, 44, 36)
DARK = (24, 23, 26)

SAY = "/usr/bin/say" if os.path.exists("/usr/bin/say") else None
VOICEVOX_URL = os.environ.get("VOICEVOX_URL")  # 例: http://localhost:50021
VOICEVOX_SPEAKER = int(os.environ.get("VOICEVOX_SPEAKER", "13"))  # 青山龍星
VOICEVOX_SPEED = float(os.environ.get("VOICEVOX_SPEED", "0.92"))

_font_cache = {}
def font(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]

def text_w(draw, s, f):
    return draw.textlength(s, font=f)

def draw_center(draw, s, y, f, fill, spacing=0):
    if spacing == 0:
        w = text_w(draw, s, f)
        draw.text(((W - w) / 2, y), s, font=f, fill=fill)
        return
    widths = [text_w(draw, ch, f) for ch in s]
    total = sum(widths) + spacing * (len(s) - 1)
    x = (W - total) / 2
    for ch, w in zip(s, widths):
        draw.text((x, y), ch, font=f, fill=fill)
        x += w + spacing

def wrap(draw, s, f, max_w):
    lines, cur = [], ""
    for ch in s:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        if text_w(draw, cur + ch, f) > max_w and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines

def fit_lines(draw, s, path, max_w, sizes, max_lines=4):
    for size in sizes:
        f = font(path, size)
        lines = wrap(draw, s, f, max_w)
        if len(lines) <= max_lines:
            return f, lines
    f = font(path, sizes[-1])
    return f, wrap(draw, s, f, max_w)

# ---------- 音声 ----------
def tts_voicevox(text, path):
    import urllib.request, urllib.parse
    q = urllib.parse.urlencode({"text": text, "speaker": VOICEVOX_SPEAKER})
    req = urllib.request.Request(f"{VOICEVOX_URL}/audio_query?{q}", method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        query = json.loads(r.read())
    query["speedScale"] = VOICEVOX_SPEED
    query["pitchScale"] = -0.02
    query["intonationScale"] = 0.9
    q2 = urllib.parse.urlencode({"speaker": VOICEVOX_SPEAKER})
    req = urllib.request.Request(
        f"{VOICEVOX_URL}/synthesis?{q2}",
        data=json.dumps(query).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        wav = r.read()
    with open(path, "wb") as fh:
        fh.write(wav)

def tts(text, path):
    if VOICEVOX_URL:
        tts_voicevox(text, path)
        return
    aiff = path + ".aiff"
    subprocess.run([SAY, "-v", "Otoya", "-r", "150", "-o", aiff, text], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", aiff,
                    "-ar", str(SR), "-ac", "1", path], check=True)
    os.remove(aiff)

def read_wav(path):
    with wave.open(path) as wf:
        n, ch, sw, sr = wf.getnframes(), wf.getnchannels(), wf.getsampwidth(), wf.getframerate()
        raw = wf.readframes(n)
    if sw == 2:
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    elif sw == 4:
        a = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648
    else:
        raise ValueError(sw)
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        idx = np.linspace(0, len(a) - 1, int(len(a) * SR / sr))
        a = np.interp(idx, np.arange(len(a)), a).astype(np.float32)
    return a

def write_wav(path, a):
    a = np.clip(a, -1, 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((a * 32767).astype(np.int16).tobytes())

def trim_silence(a, thresh=0.01, pad=0.08):
    idx = np.where(np.abs(a) > thresh)[0]
    if len(idx) == 0:
        return a
    s = max(0, idx[0] - int(pad * SR))
    e = min(len(a), idx[-1] + int(pad * SR))
    return a[s:e]

def silence(sec):
    return np.zeros(int(sec * SR), dtype=np.float32)

def bgm(sec, seed=1):
    """和風アンビエント: 低いドローン + 五音階の爪弾き + 残響。"""
    rng = random.Random(seed)
    n = int(sec * SR)
    t = np.arange(n) / SR
    out = np.zeros(n, dtype=np.float64)
    for f0, amp in [(110.0, 0.020), (164.81, 0.012), (220.0, 0.008)]:
        out += amp * np.sin(2 * np.pi * f0 * t) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.05 * t + f0))
    scale = [220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25]
    pos = 0.6
    while pos < sec - 1.0:
        f0 = rng.choice(scale)
        dur = rng.uniform(1.6, 2.6)
        m = int(dur * SR)
        tt = np.arange(m) / SR
        env = np.exp(-tt * 2.2) * np.minimum(1, tt * 80)
        tone = (np.sin(2 * np.pi * f0 * tt) + 0.35 * np.sin(2 * np.pi * f0 * 2 * tt)
                + 0.12 * np.sin(2 * np.pi * f0 * 3 * tt)) * env * 0.045
        s = int(pos * SR)
        out[s:s + m] += tone[:max(0, n - s)]
        pos += rng.uniform(1.4, 2.6)
    # 簡易残響（フィードバックディレイ）
    for delay, gain in [(0.23, 0.25), (0.41, 0.15)]:
        d = int(delay * SR)
        out[d:] += out[:-d] * gain
    fade = int(1.2 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out.astype(np.float32)

def taiko():
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = 90 * np.exp(-t * 6) + 45
    phase = 2 * np.pi * np.cumsum(f) / SR
    a = np.sin(phase) * np.exp(-t * 7) * 0.5
    noise = np.random.RandomState(0).randn(n) * np.exp(-t * 40) * 0.12
    return (a + noise).astype(np.float32)

# ---------- 画面 ----------
def paper_bg(seed=7):
    rng = np.random.RandomState(seed)
    base = np.zeros((H, W, 3), dtype=np.float32)
    for i, c in enumerate(PAPER):
        base[:, :, i] = c
    noise = rng.randn(H // 4, W // 4).astype(np.float32)
    noise = np.array(Image.fromarray(((noise - noise.min()) / (noise.ptp() + 1e-9) * 255).astype(np.uint8))
                     .resize((W, H), Image.BILINEAR), dtype=np.float32) / 255 - 0.5
    base += noise[:, :, None] * 14
    # 周辺減光
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.65)) ** 2)
    base *= (1 - 0.16 * np.clip(dist - 0.55, 0, 1) ** 2)[:, :, None]
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))

def dark_bg(seed=11):
    rng = np.random.RandomState(seed)
    base = np.zeros((H, W, 3), dtype=np.float32)
    for i, c in enumerate(DARK):
        base[:, :, i] = c
    yy = np.linspace(0, 1, H)[:, None]
    base += (yy * 22)[:, :, None] * np.array([1.0, 0.92, 0.75])
    noise = rng.randn(H // 4, W // 4).astype(np.float32)
    noise = np.array(Image.fromarray(((noise - noise.min()) / (noise.ptp() + 1e-9) * 255).astype(np.uint8))
                     .resize((W, H), Image.BILINEAR), dtype=np.float32) / 255 - 0.5
    base += noise[:, :, None] * 7
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))

def frame_border(draw, color):
    draw.rectangle([36, 36, W - 37, H - 37], outline=color, width=3)
    draw.rectangle([52, 52, W - 53, H - 53], outline=color, width=1)

def seal(draw, x, y, size=118):
    draw.rounded_rectangle([x, y, x + size, y + size], radius=14, fill=RED)
    f = font(SERIF_B, int(size * 0.42))
    draw_center_at(draw, "渋沢", x + size / 2, y + size * 0.10, f, (245, 240, 230))
    draw_center_at(draw, "栄一", x + size / 2, y + size * 0.52, f, (245, 240, 230))

def draw_center_at(draw, s, cx, y, f, fill):
    w = text_w(draw, s, f)
    draw.text((cx - w / 2, y), s, font=f, fill=fill)
def scene_hook(item):
    img = paper_bg()
    d = ImageDraw.Draw(img)
    frame_border(d, GOLD)
    draw_center(d, "渋沢栄一", 300, font(SERIF_B, 64), GOLD_D, spacing=26)
    d.line([(W / 2 - 90, 430), (W / 2 + 90, 430)], fill=GOLD, width=3)
    f, lines = fit_lines(d, item["hook"], SANS_BLK, W - 220, [118, 106, 96, 86, 76], max_lines=4)
    lh = int(f.size * 1.42)
    y = 980 - lh * len(lines) / 2
    for ln in lines:
        draw_center(d, ln, y, f, INK)
        y += lh
    draw_center(d, "― 150年前の言葉 ―", 1560, font(SERIF_M, 46), (110, 100, 86), spacing=8)
    return img

def scene_quote(item):
    img = paper_bg()
    d = ImageDraw.Draw(img)
    frame_border(d, GOLD)
    draw_center(d, "渋沢栄一", 250, font(SERIF_B, 58), GOLD_D, spacing=24)
    f, lines = fit_lines(d, item["quote"], SERIF_B, W - 240, [92, 84, 76, 68, 60], max_lines=5)
    lh = int(f.size * 1.55)
    y = 900 - lh * len(lines) / 2
    for ln in lines:
        draw_center(d, ln, y, f, INK)
        y += lh
    src = item.get("source", "")
    if src:
        draw_center(d, f"出典：{src}", y + 70, font(SERIF_M, 40), (110, 100, 86))
    seal(d, W - 240, H - 330)
    return img

def scene_modern(item):
    img = dark_bg()
    d = ImageDraw.Draw(img)
    frame_border(d, GOLD)
    draw_center(d, "現代でいうと", 300, font(SANS_B, 54), GOLD, spacing=18)
    d.line([(W / 2 - 90, 425), (W / 2 + 90, 425)], fill=GOLD, width=3)
    f, lines = fit_lines(d, item["modern"], SANS_B, W - 220, [84, 76, 68, 60, 54], max_lines=6)
    lh = int(f.size * 1.6)
    y = 1000 - lh * len(lines) / 2
    for ln in lines:
        draw_center(d, ln, y, f, (240, 236, 226))
        y += lh
    return img

def scene_cta(item):
    img = dark_bg()
    d = ImageDraw.Draw(img)
    frame_border(d, GOLD)
    draw_center(d, "あなたはどう思う？", 640, font(SANS_BLK, 92), (240, 236, 226))
    draw_center(d, "コメントで教えてください", 820, font(SANS_M, 54), (200, 192, 175))
    d.line([(W / 2 - 90, 980), (W / 2 + 90, 980)], fill=GOLD, width=3)
    draw_center(d, "毎日、渋沢栄一の言葉を", 1080, font(SERIF_M, 52), GOLD)
    draw_center(d, "現代語でお届けします", 1170, font(SERIF_M, 52), GOLD)
    seal(d, W / 2 - 59, 1400)
    return img

SCENES = [
    ("hook", scene_hook, lambda it: it["hook"]),
    ("quote", scene_quote, lambda it: it["quote_reading"]),
    ("modern", scene_modern, lambda it: it["modern_reading"]),
    ("cta", scene_cta, lambda it: "あなたはどう思う？コメントで教えてください。"),
]

# ---------- 組み立て ----------
def build_audio(item):
    os.makedirs(TMP, exist_ok=True)
    parts, marks = [], []
    t = 0.0
    lead = 0.35
    parts.append(silence(lead)); t += lead
    for i, (name, _, text_fn) in enumerate(SCENES):
        p = os.path.join(TMP, f"{item['id']}_{name}.wav")
        tts(text_fn(item), p)
        a = trim_silence(read_wav(p))
        marks.append((name, t, t + len(a) / SR))
        parts.append(a); t += len(a) / SR
        gap = 0.55 if name != "cta" else 0.9
        parts.append(silence(gap)); t += gap
    voice = np.concatenate(parts)
    total = len(voice) / SR
    music = bgm(total, seed=hash(item["id"]) % 1000)
    duck = np.ones_like(voice)
    for _, s, e in marks:
        i0, i1 = int(max(0, s - 0.15) * SR), int(min(total, e + 0.25) * SR)
        duck[i0:i1] = 0.45
    # ダッキングをなめらかに
    k = int(0.12 * SR)
    duck = np.convolve(duck, np.ones(k) / k, mode="same")
    mix = voice * 0.95 + music * duck
    # 太鼓（シーン転換）
    drum = taiko()
    for _, s, _ in marks[1:]:
        i0 = int(max(0, s - 0.18) * SR)
        seg = drum[:max(0, len(mix) - i0)]
        mix[i0:i0 + len(seg)] += seg * 0.55
    peak = np.max(np.abs(mix)) or 1
    if peak > 0.92:
        mix = mix / peak * 0.92
    return mix.astype(np.float32), marks, total
def ease(x):
    return 1 - (1 - x) ** 3

def render_video(item, stills_only=False):
    os.makedirs(OUT, exist_ok=True)
    images = {name: fn(item) for name, fn, _ in SCENES}
    if stills_only:
        for name, img in images.items():
            img.save(os.path.join(OUT, f"{item['id']}_{name}.png"))
        print(f"stills: {item['id']}")
        return
    mix, marks, total = build_audio(item)
    wav_path = os.path.join(TMP, f"{item['id']}_mix.wav")
    write_wav(wav_path, mix)
    # シーン開始時刻（音声開始の少し前から表示）
    starts = [0.0] + [max(0.0, s - 0.18) for _, s, _ in marks[1:]]
    bounds = starts + [total]
    names = [n for n, _, _ in SCENES]
    out_path = os.path.join(OUT, f"{item['id']}.mp4")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", wav_path,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_path],
        stdin=subprocess.PIPE)
    n_frames = int(total * FPS)
    fade = 0.45  # クロスフェード秒
    for fi in range(n_frames):
        t = fi / FPS
        si = max(i for i in range(len(names)) if bounds[i] <= t)
        img = images[names[si]]
        local = t - bounds[si]
        # ゆっくりズームイン
        scale = 1.0 + 0.035 * min(1.0, local / max(1.0, bounds[si + 1] - bounds[si]))
        cw, ch = int(W / scale), int(H / scale)
        x0, y0 = (W - cw) // 2, (H - ch) // 2
        frame = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)
        # 次シーンへのクロスフェード
        remain = bounds[si + 1] - t
        if si + 1 < len(names) and remain < fade:
            nxt = images[names[si + 1]]
            alpha = ease(1 - remain / fade)
            frame = Image.blend(frame, nxt, alpha * 0.9)
        # 冒頭フェードイン
        if t < 0.4:
            frame = Image.blend(Image.new("RGB", (W, H), (10, 10, 10)), frame, ease(t / 0.4))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {item['id']}")
    # メタデータ
    meta = {
        "id": item["id"],
        "duration": round(total, 2),
        "title": item["title"],
        "description": item["description"],
        "tags": item["tags"],
    }
    with open(os.path.join(OUT, f"{item['id']}.json"), "w") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
    print(f"done: {out_path} ({total:.1f}s)")

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    stills = "--stills" in sys.argv
    with open(args[0]) as fh:
        items = json.load(fh)
    if len(args) > 1:
        items = [it for it in items if it["id"] == args[1]]
        if not items:
            sys.exit(f"id not found: {args[1]}")
    for item in items:
        render_video(item, stills_only=stills)

if __name__ == "__main__":
    main()
