import io
import math
from PIL import Image, ImageDraw, ImageFont

CELL_W, CELL_H, GAP = 80, 56, 5
PAD_X, PAD_TOP, PAD_BOT = 20, 72, 28
ROWS = 9

def _font(size, bold=False):
    try:
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)
    except Exception:
        return ImageFont.load_default()

def _canvas(cols):
    W = PAD_X * 2 + cols * CELL_W + (cols - 1) * GAP + 36
    H = PAD_TOP + ROWS * (CELL_H + GAP) + PAD_BOT
    return W, H

def _draw(cols, current_row, revealed, level_name, level_emoji, bet, mult,
          game_over=None, reveal_row=None, reveal_col=None, phase=None, t=1.0):
    W, H = _canvas(cols)
    img = Image.new("RGB", (W, H), (10, 14, 26))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        f = y / H
        draw.line([(0, y), (W, y)], fill=(int(10 + f * 5), int(14 + f * 9), int(26 + f * 7)))

    draw.rectangle([0, 0, W, PAD_TOP - 8], fill=(28, 42, 82))
    draw.rectangle([0, PAD_TOP - 8, W, PAD_TOP - 6], fill=(91, 33, 182))

    f_title = _font(18, bold=True)
    f_sub = _font(12)
    f_small = _font(10)
    f_cell = _font(22)
    f_badge = _font(10, bold=True)
    f_q = _font(20, bold=True)

    draw.text((W // 2, 22), f"  Dragon Tower  {level_emoji} {level_name}", font=f_title, fill=(192, 202, 255), anchor="mm")
    if game_over == "win":
        sub = f"WON  ${bet * mult:.2f}"
        sc = (0, 230, 118)
    elif game_over == "lose":
        sub = f"BUSTED  Lost ${bet:.2f}"
        sc = (255, 51, 51)
    else:
        sub = f"Bet ${bet:.2f}   {mult:.2f}x   Payout ${bet * mult:.2f}"
        sc = (200, 210, 255)
    draw.text((W // 2, 48), sub, font=f_sub, fill=sc, anchor="mm")

    MULT_PER_ROW = {"Easy": 1.32, "Medium": 1.98, "Hard": 2.97, "Expert": 1.485, "Master": 1.98}.get(level_name, 1.32)

    for row in range(ROWS - 1, -1, -1):
        display_row = ROWS - 1 - row
        ry = PAD_TOP + display_row * (CELL_H + GAP)
        is_cur = (row == current_row) and not game_over
        is_rev = row < current_row or (game_over and row <= current_row)
        is_rev_row = (row == reveal_row)

        for col in range(cols):
            cx = PAD_X + col * (CELL_W + GAP)
            if is_rev_row:
                if col == reveal_col and phase == "revealing":
                    state = "revealing"
                elif revealed and row < len(revealed) and col < len(revealed[row]):
                    state = "egg" if revealed[row][col] else "skull"
                else:
                    state = "unknown"
            elif is_rev and revealed and row < len(revealed):
                state = "egg" if (col < len(revealed[row]) and revealed[row][col]) else "skull"
            elif is_cur:
                state = "active"
            else:
                state = "unknown"

            if state == "active":
                fill = (60, 50, 20)
                border = (217, 119, 6)
            elif state == "egg":
                fill = (20, 50, 30)
                border = (22, 163, 74)
            elif state == "skull":
                fill = (60, 15, 15)
                border = (220, 38, 38)
            elif state == "revealing":
                p = 0.5 + 0.5 * math.sin(t * math.pi * 4)
                fill = (int(60 + p * 40), int(40 + p * 20), 0)
                border = (251, 191, 36)
            else:
                fill = (18, 25, 45)
                border = (60, 80, 140)

            draw.rounded_rectangle([cx, ry, cx + CELL_W, ry + CELL_H], radius=8, fill=fill)
            draw.rounded_rectangle([cx, ry, cx + CELL_W, ry + CELL_H], radius=8, outline=border, width=2 if state in ("active", "egg", "skull", "revealing") else 1)

            cc = (cx + CELL_W // 2, ry + CELL_H // 2)
            if state == "egg":
                draw.text(cc, "🥚", font=f_cell, anchor="mm")
            elif state == "skull":
                draw.text(cc, "💀", font=f_cell, anchor="mm")
            elif state == "active":
                draw.text(cc, "?", font=f_q, fill=(217, 119, 6), anchor="mm")
            elif state == "revealing":
                draw.text(cc, "···", font=_font(14, True), fill=(251, 191, 36), anchor="mm")
            else:
                draw.text(cc, "🥚", font=_font(15), fill=(255, 255, 255), anchor="mm")

        if col == cols - 1:
            row_mult = MULT_PER_ROW ** (row + 1)
            mc = (251, 191, 36) if is_cur else (140, 150, 190)
            mx = PAD_X + cols * (CELL_W + GAP) - GAP + 4
            draw.text((mx, ry + CELL_H // 2), f"{row_mult:.2f}x", font=f_badge, fill=mc, anchor="lm")
        if is_cur:
            draw.text((PAD_X - 4, ry + CELL_H // 2), "▶", font=_font(12, True), fill=(251, 191, 36), anchor="rm")

    draw.text((W // 2, H - 8), "ZeTher Casino  •  Dragon Tower", font=f_small, fill=(100, 110, 160), anchor="mm")
    return img

def generate_tower_image(cols, current_row, revealed, level_name, level_emoji, bet, mult, game_over=None) -> bytes:
    img = _draw(cols, current_row, revealed, level_name, level_emoji, bet, mult, game_over=game_over)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()

def generate_tower_reveal_gif(cols, current_row, revealed, level_name, level_emoji, bet, mult,
                               reveal_row, reveal_col) -> bytes:
    N = 14
    frames = []
    for f in range(N):
        t = f / (N - 1)
        phase = "revealing" if f < 7 else "done"
        img = _draw(cols, current_row, revealed[:-1] if revealed else [], level_name, level_emoji, bet, mult,
                    reveal_row=reveal_row, reveal_col=reveal_col, phase=phase, t=t)
        frames.append(img)
    buf = io.BytesIO()
    p = [f.convert("P", dither=Image.Dither.NONE, palette=Image.Palette.ADAPTIVE) for f in frames]
    p[0].save(buf, "GIF", save_all=True, append_images=p[1:], loop=-1, duration=[60] * 7 + [80] * 7, optimize=False)
    return buf.getvalue()
