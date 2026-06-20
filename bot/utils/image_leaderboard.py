import io
import math
import datetime
from PIL import Image, ImageDraw, ImageFont

W, H = 660, 440
PAD = 20
COL_W = (W - PAD * 3) // 2
FRAMES = 24

def _font(size, bold=False):
    try:
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)
    except Exception:
        return ImageFont.load_default()

def _draw_frame(t, top_balance, top_wagered):
    pulse = 0.5 + 0.5 * math.sin(t * math.pi * 2)
    pulse2 = 0.5 + 0.5 * math.sin(t * math.pi * 2 + 1.5)
    img = Image.new("RGB", (W, H), (2, 14, 6))
    draw = ImageDraw.Draw(img)

    for y in range(H):
        f = y / H
        draw.line([(0, y), (W, y)], fill=(int(2 + f * 5), int(14 + f * 16), int(6 + f * 5)))

    ga = int((0.04 + pulse * 0.03) * 255)
    for gy in range(0, H, 28):
        for gx in range(0, W, 28):
            draw.ellipse([gx - 1, gy - 1, gx + 1, gy + 1], fill=(0, int(160 + pulse * 40), 60))

    draw.rectangle([0, 0, W, 65], fill=(0, int(40 + pulse * 20), 15))
    for x in range(W):
        a = int((0.6 + pulse * 0.4) * 255 * math.sin(x / W * math.pi))
        draw.point((x, 65), fill=(0, int(200 + pulse * 55), 80))

    for x in range(W):
        draw.point((x, H - 2), fill=(0, 255, 100))

    for y in range(0, H, 4):
        draw.line([(0, y), (W, y)], fill=(0, 0, 0))

    for p in range(10):
        px = int((math.sin(t * 6.28 + p * 2.4) * 0.5 + 0.5) * W)
        py = int((math.cos(t * 6.28 + p * 1.7) * 0.5 + 0.5) * H)
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(0, 255, 100))

    f_title = _font(22, bold=True)
    f_small = _font(11)
    g = int(200 + pulse * 55)
    draw.text((W // 2, 24), "  ZeTher Leaderboard", font=f_title, fill=(0, g, 90), anchor="mm")
    now = datetime.datetime.now().strftime("%b %d, %I:%M %p")
    draw.text((W // 2, 50), now, font=f_small, fill=(0, int(200 + pulse2 * 55), 80), anchor="mm")

    mid = PAD + COL_W + PAD // 2
    for y in range(72, H - PAD):
        f = (y - 72) / (H - PAD - 72)
        a = int((0.15 + pulse * 0.2) * 255 * math.sin(f * math.pi))
        draw.point((mid, y), fill=(0, int(180 + pulse * 40), 60))

    col_y = 74
    col_h = H - col_y - PAD
    _draw_col(draw, PAD, col_y, COL_W, col_h, "  Top Balance", (0, 230, 118), top_balance, "balance", pulse)
    _draw_col(draw, PAD * 2 + COL_W, col_y, COL_W, col_h, "  Top Wagered", (251, 191, 36), top_wagered, "total_wagered", pulse2)

    draw.text((W // 2, H - 8), "ZeTher Casino  •  Live Leaderboard", font=_font(10), fill=(0, 160, 60), anchor="mm")
    return img

def _draw_col(draw, x, y, w, h, title, accent, entries, key, pulse):
    draw.rectangle([x, y, x + w, y + h], fill=(0, 20, 7))
    ba = int(60 + pulse * 80)
    draw.rectangle([x, y, x + w, y + h], outline=(*accent, ba), width=1)
    for sx in range(w):
        a = int(255 * math.sin(sx / w * math.pi) * (0.5 + pulse * 0.5))
        draw.point((x + sx, y), fill=(*accent,))
    f_med = _font(13, bold=True)
    f_row = _font(12)
    f_rb = _font(12, bold=True)
    f_badge = _font(11, bold=True)
    draw.text((x + w // 2, y + 16), title, font=f_med, fill=accent, anchor="mm")
    RANK_C = [(255, 215, 0), (192, 192, 192), (205, 127, 50), (74, 222, 128), (74, 222, 128)]
    row_h = 44
    sy = y + 34
    for i in range(5):
        ry = sy + i * row_h
        if i % 2 == 0:
            draw.rectangle([x + 6, ry, x + w - 6, ry + row_h - 4], fill=(0, 180, 60))
        entry = entries[i] if i < len(entries) else None
        if entry:
            rc = RANK_C[i]
            draw.rectangle([x + 10, ry + 8, x + 36, ry + 34], fill=(*rc, 30))
            draw.rectangle([x + 10, ry + 8, x + 36, ry + 34], outline=(*rc, 120), width=1)
            draw.text((x + 23, ry + 21), f"#{i + 1}", font=f_badge, fill=rc, anchor="mm")
            name = entry["username"] if hasattr(entry, "__getitem__") else str(entry)
            val = float(entry[key]) if entry and key in dict(entry) else 0
            max_chars = (w - 82) // 7
            if len(name) > max_chars:
                name = name[:max_chars - 1] + "…"
            draw.text((x + 42, ry + 13), name, font=f_rb, fill=(209, 250, 229))
            draw.text((x + 42, ry + 28), f"${val:.2f}", font=f_rb, fill=accent)
        else:
            draw.text((x + w // 2, ry + 18), "—", font=f_row, fill=(0, 180, 60), anchor="mm")

async def generate_leaderboard_gif(top_balance, top_wagered) -> bytes:
    frames = [_draw_frame(f / FRAMES, top_balance, top_wagered) for f in range(FRAMES)]
    buf = io.BytesIO()
    p = [f.convert("P", dither=Image.Dither.NONE, palette=Image.Palette.ADAPTIVE) for f in frames]
    p[0].save(buf, "GIF", save_all=True, append_images=p[1:], loop=0, duration=60, optimize=False)
    return buf.getvalue()
