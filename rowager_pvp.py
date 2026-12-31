"""PvP games (.ttt .bjpvp .ward), .sos, .view, rain deposit requirement and scheduled rains.

Loaded from bot.py with:  import rowager_pvp; rowager_pvp.setup(globals())
"""
import asyncio
import io
import random
import secrets
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_DOWN
from typing import Optional

import discord
from PIL import Image, ImageDraw

SOS_CHANNEL_ID = 1587682554574544936
SOS_MIN = Decimal("0.50")
SOS_JOIN_SECONDS = 60
SOS_PICK_SECONDS = 60
PVP_TAX = Decimal("0.01")
CENT = Decimal("0.01")

IST = timezone(timedelta(hours=5, minutes=30))
RAIN_HOURS = (12, 15, 18, 21)
AUTO_RAIN_AMOUNT = Decimal("3")
AUTO_RAIN_SECONDS = 300
# Money that needs 1x wagering before withdrawal (streamer tips have their own 5x lock).
LOCKED_KINDS = ("deposit", "manual_deposit", "tip", "tip_received", "rain", "auto_rain", "sos_win",
                "rakeback", "rank_reward", "weekly_reward", "reward_claim", "bonus_claim", "claim",
                "daily", "promo", "credit", "admin_credit", "admin_add", "admin_addbal", "code_used",
                "affiliate_bonus", "luckydraw_prize_claim")
RAIN_DEPOSIT_REQUIRED = Decimal("1")
RAIN_DEPOSIT_DAYS = 7
OWNER_NOTICE_SECONDS = 15 * 60

G = {}  # bot.py globals
RAIN_OWNER_ID = None
RNG = secrets.SystemRandom()
_TASKS = set()


def bot():
    return G["bot"]


def money(value):
    return G["money"](value)


def font(size, bold=True):
    return G["_waifu_font"](size, bold)


def clean_name(user):
    return G["_mr_clean_name"](user)


def spawn(coro):
    task = asyncio.create_task(coro)
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return task


# ------------------------------------------------------------------ database
_ready = False


async def tables():
    global _ready
    if _ready:
        return
    await bot().db.pool.execute("""
        CREATE TABLE IF NOT EXISTS pvp_escrow (
            game_id TEXT NOT NULL, user_id BIGINT NOT NULL,
            amount NUMERIC(20,8) NOT NULL, funded NUMERIC(20,8) NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (game_id, user_id));
        CREATE TABLE IF NOT EXISTS rain_wager_locks (
            user_id BIGINT PRIMARY KEY, target NUMERIC(20,8) NOT NULL);
    """)
    # A trigger on the ledger catches every way money arrives, including database.py.
    kinds = ",".join(f"'{k}'" for k in LOCKED_KINDS)
    await bot().db.pool.execute(f"""
        CREATE OR REPLACE FUNCTION rowager_wager_1x() RETURNS trigger AS $$
        BEGIN
            IF NEW.amount > 0 AND NEW.kind IN ({kinds}) THEN
                INSERT INTO rain_wager_locks(user_id, target)
                SELECT user_id, COALESCE(wagered,0) + NEW.amount FROM users WHERE user_id = NEW.user_id
                ON CONFLICT (user_id) DO UPDATE SET
                    target = GREATEST(rain_wager_locks.target, EXCLUDED.target - NEW.amount) + NEW.amount;
            END IF;
            RETURN NEW;
        END $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS rowager_wager_1x ON transactions;
        CREATE TRIGGER rowager_wager_1x AFTER INSERT ON transactions
            FOR EACH ROW EXECUTE PROCEDURE rowager_wager_1x();
    """)
    _ready = True


async def take_stakes(game_id, user_ids, amount):
    """Take the stake from every user, or from nobody. Returns the id that could not pay."""
    await tables()

    class Short(Exception):
        pass

    try:
        async with bot().db.pool.acquire() as conn:
            async with conn.transaction():
                for uid in sorted(user_ids):
                    await conn.execute("INSERT INTO users(user_id) VALUES($1) ON CONFLICT DO NOTHING", uid)
                    old = await conn.fetchrow(
                        "SELECT balance, frozen, deposit_funded_balance AS funded "
                        "FROM users WHERE user_id=$1 FOR UPDATE", uid)
                    if old["frozen"] or Decimal(str(old["balance"])) < amount:
                        raise Short(uid)
                    funded = min(Decimal(str(old["funded"] or 0)), amount)
                    balance = await conn.fetchval(
                        "UPDATE users SET balance=balance-$2, deposit_funded_balance="
                        "deposit_funded_balance-$3, updated_at=NOW() WHERE user_id=$1 RETURNING balance",
                        uid, amount, funded)
                    await conn.execute(
                        "INSERT INTO transactions(user_id,kind,amount,balance_after,note) "
                        "VALUES($1,'pvp_stake',$2,$3,$4)", uid, -amount, balance, game_id)
                    await conn.execute(
                        "INSERT INTO pvp_escrow(game_id,user_id,amount,funded) VALUES($1,$2,$3,$4)",
                        game_id, uid, amount, funded)
    except Short as exc:
        return exc.args[0]
    return None


async def settle(game_id, payouts=None):
    """Close a game exactly once. payouts=None refunds every stake."""
    async with bot().db.pool.acquire() as conn:
        async with conn.transaction():
            rows = await conn.fetch(
                "DELETE FROM pvp_escrow WHERE game_id=$1 RETURNING user_id, amount, funded", game_id)
            if not rows:
                return False
            refund = payouts is None
            if refund:
                payouts = {r["user_id"]: Decimal(str(r["amount"])) for r in rows}
            funded = {r["user_id"]: Decimal(str(r["funded"])) for r in rows}
            for uid, value in payouts.items():
                if value <= 0:
                    continue
                balance = await conn.fetchval(
                    "UPDATE users SET balance=balance+$2, deposit_funded_balance=deposit_funded_balance+$3, "
                    "updated_at=NOW() WHERE user_id=$1 RETURNING balance",
                    uid, value, funded.get(uid, Decimal("0")) if refund else Decimal("0"))
                await conn.execute(
                    "INSERT INTO transactions(user_id,kind,amount,balance_after,note) VALUES($1,$2,$3,$4,$5)",
                    uid, "pvp_refund" if refund or (game_id.startswith("sos-") and uid in funded)
                    else "sos_win" if game_id.startswith("sos-") else "pvp_win", value, balance, game_id)
    return True


def winner_payout(bet):
    return (bet * 2 * (1 - PVP_TAX)).quantize(CENT, rounding=ROUND_DOWN)


async def rain_lock_left(user_id):
    await tables()
    left = await bot().db.pool.fetchval(
        "SELECT l.target-COALESCE(u.wagered,0) FROM rain_wager_locks l "
        "JOIN users u ON u.user_id=l.user_id WHERE l.user_id=$1", user_id)
    return max(Decimal("0"), Decimal(str(left or 0)))


async def recent_deposit(user_id):
    total = await bot().db.pool.fetchval(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=$1 "
        "AND kind IN ('deposit','manual_deposit') AND created_at > NOW() - make_interval(days => $2)",
        user_id, RAIN_DEPOSIT_DAYS)
    return Decimal(str(total or 0))


async def rain_requirement_message(user_id):
    have = await recent_deposit(user_id)
    if have >= RAIN_DEPOSIT_REQUIRED:
        return None
    return (f"You need **{money(RAIN_DEPOSIT_REQUIRED)}** deposited in the last {RAIN_DEPOSIT_DAYS} days "
            f"to join rain (you have **{money(have)}**).")


# ------------------------------------------------------------------ layout helpers
def layout(text, buttons=(), image=None, timeout=None, row_size=3, view=None):
    view = view or discord.ui.LayoutView(timeout=timeout)
    view.clear_items()
    children = [discord.ui.TextDisplay(text)]
    if image:
        children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=f"attachment://{image}")))
    buttons = list(buttons)
    for i in range(0, len(buttons), row_size):
        children.append(discord.ui.ActionRow(*buttons[i:i + row_size]))
    view.add_item(discord.ui.Container(*children, accent_colour=discord.Colour(0x0642FF)))
    return view


def button(label, style, callback, **kwargs):
    item = discord.ui.Button(label=label, style=style, **kwargs)
    item.callback = callback
    return item


def only(*users):
    return discord.AllowedMentions(users=list(users), everyone=False, roles=False)


NO_PING = discord.AllowedMentions.none()


async def whisper(interaction, text):
    await interaction.response.send_message(text, ephemeral=True)


def png(image, name):
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    out.seek(0)
    return discord.File(out, filename=name)


# ------------------------------------------------------------------ challenge (shared by all PvP)
class Challenge(discord.ui.LayoutView):
    def __init__(self, title, host, guest, bet, start):
        super().__init__(timeout=60)
        self.title, self.host, self.guest, self.bet, self.start = title, host, guest, bet, start
        self.message = None
        self.done = False
        self.draw(buttons=(button("Accept", discord.ButtonStyle.success, self.accept),
                           button("Decline", discord.ButtonStyle.danger, self.decline)))

    def draw(self, note="", buttons=()):
        text = (f"## {self.title}\n{self.host.mention} has challenged {self.guest.mention}\n\n"
                f"**Bet Amount:** {money(self.bet)} each\n**Winner gets:** {money(winner_payout(self.bet))}")
        layout(text + (f"\n\n{note}" if note else ""), buttons, view=self)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.guest.id:
            await whisper(interaction, "Only the challenged player can accept or decline.")
            return False
        return True

    async def accept(self, interaction):
        if self.done:
            return await whisper(interaction, "This challenge is closed.")
        self.done = True
        for user in (self.host, self.guest):
            left = await G["_tip_lock_left"](user.id)
            if left > 0:
                self.done = False
                return await whisper(interaction, f"{user.display_name} must wager {money(left)} more before PvP.")
        game_id = "pvp-" + secrets.token_hex(8)
        short = await take_stakes(game_id, (self.host.id, self.guest.id), self.bet)
        if short:
            self.done = False
            who = "You don't" if short == self.guest.id else f"{self.host.display_name} doesn't"
            return await whisper(interaction, f"{who} have enough balance.")
        self.stop()
        try:
            await self.start(interaction, game_id, self.host, self.guest, self.bet)
        except Exception:
            await settle(game_id)
            raise

    async def decline(self, interaction):
        if self.done:
            return await whisper(interaction, "This challenge is closed.")
        self.done = True
        self.stop()
        self.draw("Challenge declined.")
        await interaction.response.edit_message(view=self, allowed_mentions=NO_PING)

    async def on_timeout(self):
        if not self.done and self.message:
            self.done = True
            self.draw("Challenge expired.")
            await self.message.edit(view=self, allowed_mentions=NO_PING)


async def challenge(interaction, title, user, amount, start):
    ctx, host = interaction._ctx, interaction.user
    if ctx.guild is None:
        return await ctx.send("PvP only works in a server.")
    if user.bot or user.id == host.id:
        return await ctx.send("Challenge another player.")
    bet = G["normalize_amount"](amount.replace("$", ""))
    if bet is None or bet != bet.quantize(CENT, rounding=ROUND_DOWN) or bet < G["MIN_BET"]:
        return await ctx.send(f"Minimum bet is {money(G['MIN_BET'])}, in whole cents.")
    left = await G["_tip_lock_left"](host.id)
    if left > 0:
        return await ctx.send(f"Wager **{money(left)}** more before you can play PvP.")
    if await bot().get_crypto_balance(host.id) < bet:
        return await ctx.send("You don't have enough balance.")
    view = Challenge(title, host, user, bet, start)
    view.message = await ctx.send(view=view, allowed_mentions=only(user))


# ------------------------------------------------------------------ tic tac toe
LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))
MARKS = ("🔵", "❌")


def ttt_winner(board):
    for a, b, c in LINES:
        if board[a] is not None and board[a] == board[b] == board[c]:
            return board[a]
    return None


class TicTacToe(discord.ui.LayoutView):
    def __init__(self, game_id, players, bet):
        super().__init__(timeout=60)
        self.game_id, self.players, self.bet = game_id, players, bet
        self.board, self.turn, self.over, self.message = [None] * 9, 0, False, None
        self.lock = asyncio.Lock()
        self.draw()

    def draw(self, result=""):
        cells = []
        for i, mark in enumerate(self.board):
            async def press(interaction, index=i):
                await self.move(interaction, index)
            extra = {"emoji": MARKS[mark]} if mark is not None else {}
            cells.append(button(None if extra else "\u200b", discord.ButtonStyle.secondary, press,
                                disabled=self.over or mark is not None, **extra))
        a, b = self.players
        status = result or f"Turn: {self.players[self.turn].mention} {MARKS[self.turn]}"
        layout(f"## Tic Tac Toe PvP\n🔵 - {a.mention}\n❌ - {b.mention}\n"
               f"**Bet:** {money(self.bet)} each\n\n{status}", cells, view=self)

    async def interaction_check(self, interaction):
        if interaction.user.id not in [p.id for p in self.players]:
            await whisper(interaction, "This is not your game.")
            return False
        if interaction.user.id != self.players[self.turn].id:
            await whisper(interaction, "Wait for your turn.")
            return False
        return True

    async def move(self, interaction, index):
        async with self.lock:
            if self.over or self.board[index] is not None or interaction.user.id != self.players[self.turn].id:
                return await whisper(interaction, "That move is no longer available.")
            self.board[index] = self.turn
            result = ""
            if ttt_winner(self.board) is not None:
                winner, pay = self.players[self.turn], winner_payout(self.bet)
                await settle(self.game_id, {winner.id: pay})
                result = f"🏆 {winner.mention} wins **{money(pay)}**"
            elif all(v is not None for v in self.board):
                await settle(self.game_id)
                result = "Draw. Both bets refunded, no tax."
            if result:
                self.over = True
                self.stop()
            else:
                self.turn = 1 - self.turn
            self.draw(result)
            await interaction.response.edit_message(view=self, allowed_mentions=NO_PING)

    async def on_timeout(self):
        async with self.lock:
            if self.over:
                return
            self.over = True
            winner, pay = self.players[1 - self.turn], winner_payout(self.bet)
            await settle(self.game_id, {winner.id: pay})
            self.draw(f"Time ran out. {winner.mention} wins **{money(pay)}**")
            if self.message:
                await self.message.edit(view=self, allowed_mentions=NO_PING)


async def start_ttt(interaction, game_id, host, guest, bet):
    game = TicTacToe(game_id, (host, guest), bet)
    await interaction.response.edit_message(view=game, allowed_mentions=NO_PING)
    game.message = interaction.message


# ------------------------------------------------------------------ blackjack PvP
SUITS = "♠♥♦♣"
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")


def hand_value(cards):
    total = sum(11 if r == "A" else 10 if r in ("J", "Q", "K") else int(r) for r, _ in cards)
    aces = sum(r == "A" for r, _ in cards)
    while total > 21 and aces:
        total, aces = total - 10, aces - 1
    return total


def bj_image(names, hands, reveal):
    widest = max(len(h) for h in hands)
    width = max(700, 60 + widest * 120)
    img = Image.new("RGB", (width, 500), (11, 30, 22))
    d = ImageDraw.Draw(img)
    for row, (name, cards) in enumerate(zip(names, hands)):
        top = 20 + row * 240
        hidden = row == 0 and not reveal
        score = "?" if hidden else str(hand_value(cards))
        d.text((30, top), f"{name[:18]}  •  {score}", font=font(30), fill=(255, 255, 255))
        for i, (rank, suit) in enumerate(cards):
            x, y = 30 + i * 120, top + 50
            if hidden and i == 0:
                d.rounded_rectangle((x, y, x + 105, y + 150), 12, fill=(6, 66, 255), outline=(255, 255, 255), width=4)
                d.text((x + 52, y + 75), "?", font=font(56), fill=(255, 255, 255), anchor="mm")
                continue
            colour = (200, 35, 50) if suit in "♥♦" else (20, 20, 30)
            d.rounded_rectangle((x, y, x + 105, y + 150), 12, fill=(248, 248, 250))
            d.text((x + 12, y + 8), rank, font=font(34), fill=colour)
            d.text((x + 56, y + 95), suit, font=font(64), fill=colour, anchor="mm")
    return png(img, "bjpvp.png")


class BlackjackPvP(discord.ui.LayoutView):
    def __init__(self, game_id, players, bet):
        super().__init__(timeout=45)
        self.game_id, self.players, self.bet = game_id, players, bet
        self.deck = [(r, s) for r in RANKS for s in SUITS]
        RNG.shuffle(self.deck)
        self.hands = [[self.deck.pop(), self.deck.pop()] for _ in players]
        self.turn, self.over, self.result, self.message = 0, False, "", None
        self.lock = asyncio.Lock()

    async def advance(self):
        """Skip players already on 21, then finish when nobody is left to act."""
        if hand_value(self.hands[0]) > 21:
            return await self.finish()
        while self.turn < 2 and hand_value(self.hands[self.turn]) >= 21:
            self.turn += 1
        if self.turn >= 2:
            await self.finish()

    async def finish(self):
        self.over = True
        self.stop()
        a, b = (hand_value(h) for h in self.hands)
        winner = 1 if a > 21 else 0 if b > 21 or a > b else 1 if b > a else None
        if winner is None:
            await settle(self.game_id)
            self.result = "Push. Both bets refunded, no tax."
        else:
            pay = winner_payout(self.bet)
            await settle(self.game_id, {self.players[winner].id: pay})
            self.result = f"🏆 {self.players[winner].mention} wins **{money(pay)}**"

    def render(self):
        buttons = []
        if not self.over:
            buttons = [button("Hit", discord.ButtonStyle.primary, self.hit),
                       button("Stand", discord.ButtonStyle.secondary, self.stand),
                       button("My cards", discord.ButtonStyle.success, self.peek)]
        a, b = self.players
        status = self.result or f"Turn: {self.players[self.turn].mention}"
        layout(f"## Blackjack PvP\n{a.mention} vs {b.mention}\n**Bet:** {money(self.bet)} each\n\n{status}",
               buttons, image="bjpvp.png", view=self)
        return bj_image([clean_name(p) for p in self.players], self.hands, self.over)

    async def interaction_check(self, interaction):
        if interaction.user.id not in [p.id for p in self.players]:
            await whisper(interaction, "This is not your game.")
            return False
        return True

    async def peek(self, interaction):
        index = [p.id for p in self.players].index(interaction.user.id)
        cards = " ".join(r + s for r, s in self.hands[index])
        await whisper(interaction, f"Your cards: **{cards}** ({hand_value(self.hands[index])})")

    async def act(self, interaction, hit):
        async with self.lock:
            if self.over or interaction.user.id != self.players[self.turn].id:
                return await whisper(interaction, "It is not your turn.")
            await interaction.response.defer()
            if hit:
                self.hands[self.turn].append(self.deck.pop())
            else:
                self.turn += 1
            await self.advance()
            file = self.render()
            await interaction.message.edit(view=self, attachments=[file], allowed_mentions=NO_PING)

    async def hit(self, interaction):
        await self.act(interaction, True)

    async def stand(self, interaction):
        await self.act(interaction, False)

    async def on_timeout(self):
        # Anyone who has not finished stands on their current cards.
        async with self.lock:
            if self.over:
                return
            await self.finish()
            file = self.render()
            if self.message:
                await self.message.edit(view=self, attachments=[file], allowed_mentions=NO_PING)


async def start_bj(interaction, game_id, host, guest, bet):
    game = BlackjackPvP(game_id, (host, guest), bet)
    await interaction.response.defer()
    await game.advance()
    file = game.render()
    await interaction.message.edit(view=game, attachments=[file], allowed_mentions=NO_PING)
    game.message = interaction.message


# ------------------------------------------------------------------ ward (dice PvP)
PIPS = {1: (4,), 2: (0, 8), 3: (0, 4, 8), 4: (0, 2, 6, 8), 5: (0, 2, 4, 6, 8), 6: (0, 2, 3, 5, 6, 8)}
ROLL_RIGHT_MS, ROLL_GAP_MS, FRAME_MS = 2000, 2000, 100


def draw_die(d, cx, cy, value, wobble):
    half = 100
    cy += wobble
    d.rounded_rectangle((cx - half, cy - half, cx + half, cy + half), 30, fill=(245, 245, 248))
    for cell in PIPS[value]:
        x, y = cx + (cell % 3 - 1) * 56, cy + (cell // 3 - 1) * 56
        d.ellipse((x - 20, y - 20, x + 20, y + 20), fill=(12, 12, 18))


def ward_gif(names, rolls):
    """Right die stops first, the left die two seconds later. Plays once."""
    right_stop = ROLL_RIGHT_MS // FRAME_MS
    left_stop = (ROLL_RIGHT_MS + ROLL_GAP_MS) // FRAME_MS
    frames = []
    for f in range(left_stop + 1):
        img = Image.new("RGB", (720, 380), (0, 0, 0))
        d = ImageDraw.Draw(img)
        for i, (cx, stop) in enumerate(((180, left_stop), (540, right_stop))):
            rolling = f < stop
            value = (f * (i * 2 + 1) + i * 3) % 6 + 1 if rolling else rolls[i]
            draw_die(d, cx, 160, value, (14 if f % 2 else -14) if rolling else 0)
            d.text((cx, 325), names[i][:16], font=font(32), fill=(255, 255, 255), anchor="mm")
        frames.append(img)
    out = io.BytesIO()
    frames[0].save(out, "GIF", save_all=True, append_images=frames[1:], duration=FRAME_MS)
    out.seek(0)
    return discord.File(out, filename="ward.gif")


async def start_ward(interaction, game_id, host, guest, bet):
    await interaction.response.defer()
    rolls = (RNG.randint(1, 6), RNG.randint(1, 6))
    file = await asyncio.to_thread(ward_gif, [clean_name(host), clean_name(guest)], rolls)
    head = f"## Ward PvP\n{host.mention} vs {guest.mention}\n**Bet:** {money(bet)} each"
    await interaction.message.edit(view=layout(head + "\n\nRolling...", image="ward.gif"),
                                   attachments=[file], allowed_mentions=NO_PING)
    # The money is settled now; the text waits for the animation.
    if rolls[0] == rolls[1]:
        await settle(game_id)
        result = f"Tie ({rolls[0]} - {rolls[1]}). Both bets refunded, no tax."
    else:
        winner = host if rolls[0] > rolls[1] else guest
        pay = winner_payout(bet)
        await settle(game_id, {winner.id: pay})
        result = f"🏆 {winner.mention} wins **{money(pay)}** ({rolls[0]} - {rolls[1]})"
    await asyncio.sleep((ROLL_RIGHT_MS + ROLL_GAP_MS) / 1000 + 0.5)
    await interaction.message.edit(view=layout(f"{head}\n\n{result}", image="ward.gif"), allowed_mentions=NO_PING)


# ------------------------------------------------------------------ split or steal
def sos_outcome(prize, choices):
    """choices: two of 'split' / 'steal' / None. Returns (share_a, share_b, back_to_host)."""
    zero = Decimal("0")
    a, b = choices
    if a is None or b is None or a == b == "steal":
        return zero, zero, prize
    if a == b:
        half = (prize / 2).quantize(CENT, rounding=ROUND_DOWN)
        return half, half, prize - half * 2
    return (prize, zero, zero) if a == "steal" else (zero, prize, zero)


def circle_avatar(img, data, x, y, size):
    if not data:
        ImageDraw.Draw(img).ellipse((x, y, x + size, y + size), fill=(6, 66, 255))
        return
    avatar = Image.open(io.BytesIO(data)).convert("RGB").resize((size, size))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    img.paste(avatar, (x, y), mask)


def sos_card(host, prize, players=(), results=()):
    """host and players are (name, avatar_bytes). results are (choice, share)."""
    white, muted, panel, edge = (245, 247, 255), (135, 150, 190), (20, 34, 72), (52, 72, 130)
    img = Image.new("RGB", (1620, 975), (9, 16, 38))
    d = ImageDraw.Draw(img)
    d.text((76, 74), "Rowager", font=font(48), fill=white, anchor="lm")
    d.text((1548, 74), "Split or Steal", font=font(26, False), fill=muted, anchor="rm")
    d.line((72, 130, 1548, 130), fill=edge, width=2)
    d.rounded_rectangle((72, 170, 716, 289), 30, fill=panel)
    circle_avatar(img, host[1], 98, 194, 72)
    d.text((195, 207), "HOSTED BY", font=font(16), fill=muted, anchor="lm")
    d.text((195, 246), host[0][:24], font=font(36), fill=white, anchor="lm")
    d.text((1548, 195), "PRIZE", font=font(16), fill=muted, anchor="rm")
    d.text((1548, 250), money(prize), font=font(64), fill=(215, 243, 107), anchor="rm")
    for i, left in enumerate((72, 834)):
        d.rounded_rectangle((left, 342, left + 714, 866), 30, fill=panel, outline=edge, width=2)
        name, avatar = players[i] if players else ("Waiting...", None)
        circle_avatar(img, avatar, left + 32, 374, 66)
        d.text((left + 120, 408), name[:24], font=font(34), fill=white, anchor="lm")
        d.line((left + 36, 468, left + 678, 468), fill=edge, width=2)
        if results:
            choice, share = results[i]
            label = choice.title() if choice else "No pick"
            colour = {"split": (215, 243, 107), "steal": (238, 171, 176)}.get(choice, muted)
            d.text((left + 357, 590), label, font=font(66), fill=colour, anchor="mm")
            d.text((left + 357, 715), money(share), font=font(72),
                   fill=(215, 243, 107) if share > 0 else muted, anchor="mm")
        else:
            d.text((left + 357, 650), "?", font=font(130), fill=muted, anchor="mm")
    return png(img, "sos.png")


class SosGame:
    def __init__(self, game_id, host, prize):
        self.game_id, self.host, self.prize = game_id, host, prize
        self.joined, self.players, self.choices = {}, [], {}
        self.open = True
        self.all_picked = asyncio.Event()

    async def join(self, interaction):
        uid = interaction.user.id
        if not self.open:
            return await whisper(interaction, "Joining has closed.")
        if uid == self.host.id or interaction.user.bot:
            return await whisper(interaction, "You cannot join your own game.")
        if uid in self.joined:
            return await whisper(interaction, "You already joined.")
        self.joined[uid] = interaction.user
        await whisper(interaction, f"You joined. {len(self.joined)} in so far.")

    async def pick(self, interaction, choice):
        uid = interaction.user.id
        if uid not in [p.id for p in self.players]:
            return await whisper(interaction, "Only the two selected players can choose.")
        if uid in self.choices or self.all_picked.is_set():
            return await whisper(interaction, "Your choice is already locked.")
        self.choices[uid] = choice
        if len(self.choices) == 2:
            self.all_picked.set()
        await whisper(interaction, f"You chose **{choice.title()}**.")

    async def run(self, message):
        try:
            ends = int(time.time()) + SOS_PICK_SECONDS
            await asyncio.sleep(SOS_JOIN_SECONDS)
            self.open = False
            host = (clean_name(self.host), await G["_mr_avatar_bytes"](self.host))
            if len(self.joined) < 2:
                await settle(self.game_id)
                return await message.edit(
                    view=layout(f"## Split or Steal\nNot enough players. {money(self.prize)} returned to "
                                f"{self.host.mention}.", image="sos.png"), allowed_mentions=NO_PING)
            self.players = RNG.sample(list(self.joined.values()), 2)
            cards = [(clean_name(p), await G["_mr_avatar_bytes"](p)) for p in self.players]

            async def split(interaction):
                await self.pick(interaction, "split")

            async def steal(interaction):
                await self.pick(interaction, "steal")

            ends = int(time.time()) + SOS_PICK_SECONDS
            a, b = self.players
            view = layout(f"## Split or Steal\n{a.mention} and {b.mention}, choose <t:{ends}:R>.",
                          (button("Split", discord.ButtonStyle.success, split),
                           button("Steal", discord.ButtonStyle.danger, steal)), image="sos.png")
            await message.edit(view=view, attachments=[sos_card(host, self.prize, cards)],
                               allowed_mentions=only(a, b))
            try:
                await asyncio.wait_for(self.all_picked.wait(), SOS_PICK_SECONDS)
            except asyncio.TimeoutError:
                pass
            self.all_picked.set()
            choices = [self.choices.get(p.id) for p in self.players]
            share_a, share_b, back = sos_outcome(self.prize, choices)
            await settle(self.game_id, {a.id: share_a, b.id: share_b, self.host.id: back})
            note = f"{money(back)} returned to {self.host.mention}." if back else "Prize paid."
            card = sos_card(host, self.prize, cards, ((choices[0], share_a), (choices[1], share_b)))
            await message.edit(view=layout(f"## Split or Steal\n{note}", image="sos.png"),
                               attachments=[card], allowed_mentions=NO_PING)
        except Exception as exc:
            print(f"[SOS] {type(exc).__name__}: {exc}")
            await settle(self.game_id)  # does nothing if already paid


async def run_sos(interaction, amount):
    ctx, host = interaction._ctx, interaction.user
    prize = G["normalize_amount"](amount.replace("$", ""))
    if prize is None or prize != prize.quantize(CENT, rounding=ROUND_DOWN) or prize < SOS_MIN:
        return await ctx.send(f"Minimum SOS is {money(SOS_MIN)}, in whole cents.")
    left = await G["_tip_lock_left"](host.id)
    if left > 0:
        return await ctx.send(f"Wager **{money(left)}** more before you can host SOS.")
    channel = bot().get_channel(SOS_CHANNEL_ID) or await bot().fetch_channel(SOS_CHANNEL_ID)
    game_id = "sos-" + secrets.token_hex(8)
    if await take_stakes(game_id, (host.id,), prize):
        return await ctx.send("You don't have enough balance.")
    try:
        game = SosGame(game_id, host, prize)
        card = sos_card((clean_name(host), await G["_mr_avatar_bytes"](host)), prize)
        ends = int(time.time()) + SOS_JOIN_SECONDS
        view = layout(f"## Split or Steal\nHosted by {host.mention}. Two joiners are picked <t:{ends}:R>.",
                      (button("Join", discord.ButtonStyle.success, game.join),), image="sos.png")
        message = await channel.send(view=view, file=card, allowed_mentions=NO_PING)
    except Exception:
        await settle(game_id)
        raise
    spawn(game.run(message))
    if ctx.channel.id != channel.id:
        await ctx.send(f"Split or Steal started in {channel.mention}.")


# ------------------------------------------------------------------ scheduled rain
def next_rain(now):
    """Next scheduled rain time (IST) strictly after now."""
    for day in (0, 1):
        for hour in RAIN_HOURS:
            when = (now + timedelta(days=day)).replace(hour=hour, minute=0, second=0, microsecond=0)
            if when > now:
                return when


async def ask_owner(when):
    """DM the owner. Returns a dict whose 'required' value the buttons change."""
    choice = {"required": True}
    try:
        owner_id = int(RAIN_OWNER_ID or G["config"].OWNER_ID)
        owner = bot().get_user(owner_id) or await bot().fetch_user(owner_id)
        view = discord.ui.LayoutView(timeout=OWNER_NOTICE_SECONDS)
        head = (f"## Rain at {when:%I:%M %p} IST\n{money(AUTO_RAIN_AMOUNT)} rain. "
                f"Require {money(RAIN_DEPOSIT_REQUIRED)} deposited in the last {RAIN_DEPOSIT_DAYS} days?")

        def show():
            picked = "Requirement ON" if choice["required"] else "No requirement"
            layout(f"{head}\n\n**{picked}**", (button("Req", discord.ButtonStyle.success, req),
                                               button("No req", discord.ButtonStyle.danger, noreq)), view=view)

        async def select(interaction, required):
            if datetime.now(IST) >= when:
                return await whisper(interaction, "That rain has already started.")
            choice["required"] = required
            show()
            await interaction.response.edit_message(view=view)

        async def req(interaction):
            await select(interaction, True)

        async def noreq(interaction):
            await select(interaction, False)

        show()
        await owner.send(view=view)
    except Exception as exc:
        print(f"[AUTO RAIN] Could not DM the owner, requirement stays on: {type(exc).__name__}: {exc}")
    return choice


async def pay_auto_rain(user_id, share, rain_id):
    """Credit one share. The ledger trigger adds its 1x wagering requirement."""
    async with bot().db.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("INSERT INTO users(user_id) VALUES($1) ON CONFLICT DO NOTHING", user_id)
            balance = await conn.fetchval(
                "UPDATE users SET balance=balance+$2, updated_at=NOW() "
                "WHERE user_id=$1 AND frozen=FALSE RETURNING balance", user_id, share)
            if balance is None:
                return False
            await conn.execute(
                "INSERT INTO transactions(user_id,kind,amount,balance_after,note) "
                "VALUES($1,'auto_rain',$2,$3,$4)", user_id, share, balance, rain_id)
    return True


async def run_auto_rain(required):
    await tables()
    channel_id = int(getattr(bot(), "rain_log_channel_id", 0) or G["BETIFY_RAIN_CHANNEL_ID"])
    channel = bot().get_channel(channel_id) or await bot().fetch_channel(channel_id)
    players, closed = [], []
    rain_id = "autorain-" + secrets.token_hex(6)

    async def join(interaction):
        uid = interaction.user.id
        if closed:
            return await whisper(interaction, "This rain has already ended.")
        if uid in players:
            return await whisper(interaction, "You already joined this rain.")
        if required:
            problem = await rain_requirement_message(uid)
            if problem:
                return await whisper(interaction, problem)
        if closed or uid in players:
            return await whisper(interaction, "You already joined, or the rain ended.")
        players.append(uid)
        await whisper(interaction, f"You joined the rain. {len(players)} joined so far.")

    rule = (f"Needs {money(RAIN_DEPOSIT_REQUIRED)} deposited in the last {RAIN_DEPOSIT_DAYS} days."
            if required else "No deposit requirement.")
    head = f"## {money(AUTO_RAIN_AMOUNT)} Rain\n{rule}\n1x wagering before withdrawal."
    ends = int(time.time()) + AUTO_RAIN_SECONDS
    gif = await asyncio.to_thread(G["_rw_rain_gif"], AUTO_RAIN_AMOUNT)
    message = await channel.send(
        view=layout(f"{head}\n\nEnds <t:{ends}:R>",
                    (button("Join Rain", discord.ButtonStyle.success, join),), image="rain.gif"),
        file=discord.File(io.BytesIO(gif), filename="rain.gif"), allowed_mentions=NO_PING)
    await asyncio.sleep(AUTO_RAIN_SECONDS)
    closed.append(True)
    paid = 0
    for uid, share in G["_split_rain_pool"](AUTO_RAIN_AMOUNT, players).items():
        try:
            paid += await pay_auto_rain(uid, share, rain_id)
        except Exception as exc:
            print(f"[AUTO RAIN] {uid}: {type(exc).__name__}: {exc}")
    result = f"Rain over. {paid} player(s) paid." if paid else "Rain over. Nobody was paid."
    await message.edit(view=layout(f"{head}\n\n{result}", image="rain.gif"), allowed_mentions=NO_PING)


async def rain_scheduler():
    last = datetime.now(IST)
    while True:
        try:
            when = next_rain(max(last, datetime.now(IST)))
            await asyncio.sleep(max(0, (when - datetime.now(IST)).total_seconds() - OWNER_NOTICE_SECONDS))
            choice = await ask_owner(when)
            await asyncio.sleep(max(0, (when - datetime.now(IST)).total_seconds()))
            last = when
            key = f"autorain:{when:%Y%m%d%H}"
            if str(await bot().db.setting(key, "0")) == "1":
                continue
            await bot().db.set_setting(key, "1")
            spawn(run_auto_rain(choice["required"]))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[AUTO RAIN] {type(exc).__name__}: {exc}")
            await asyncio.sleep(60)


# ------------------------------------------------------------------ .pvp menu
PVP_GAMES = (("Tic Tac Toe", ".ttt @user amount", None), ("Blackjack", ".bjpvp @user amount", "cards"),
             ("Ward", ".ward @user amount", "dice"), ("Split or Steal", ".sos amount", "coin"))


def pvp_image():
    """Same style as the .games card."""
    img, d = G["_rw_frame"](1200, 370, "Rowager PvP")
    for i, (label, usage, icon) in enumerate(PVP_GAMES):
        x, y = 64 + i * 272, 116
        G["_t_block"](d, (x, y, x + 252, y + 170))
        if icon:
            G["_MK"].game_icon(d, icon, x + 126, y + 58, 1.3, u=1)
        else:
            d.text((x + 126, y + 58), "X O", font=font(56), fill=(255, 255, 255), anchor="mm")
        d.rectangle((x + 2, y + 112, x + 250, y + 168), fill=G["_RW_HEAD"])
        G["_rw_text"](d, (x + 126, y + 129), label, 21, (255, 255, 255), anchor="mm", max_w=236)
        G["_rw_text"](d, (x + 126, y + 153), usage, 17, (214, 226, 255), anchor="mm", max_w=236)
    return G["_rw_png"](img, "rowager_pvp.png")


# ------------------------------------------------------------------ setup
def setup(g):
    G.update(g)
    prefix_command, owner = g["prefix_command"], g["bot"]

    @prefix_command(name="ttt")
    async def ttt_command(interaction, user: discord.Member, amount: str):
        await challenge(interaction, "Tic Tac Toe PvP", user, amount, start_ttt)

    @prefix_command(name="bjpvp")
    async def bjpvp_command(interaction, user: discord.Member, amount: str):
        await challenge(interaction, "Blackjack PvP", user, amount, start_bj)

    @prefix_command(name="ward")
    async def ward_command(interaction, user: discord.Member, amount: str):
        await challenge(interaction, "Ward PvP (Dice)", user, amount, start_ward)

    @prefix_command(name="sos")
    async def sos_command(interaction, amount: str):
        await run_sos(interaction, amount)

    @prefix_command(name="view")
    async def view_command(interaction, user: Optional[discord.User] = None):
        user = user or interaction.user
        rows = await owner.db.pool.fetch(
            "SELECT user_id, created_at FROM affiliate_referrals WHERE affiliate_id=$1 "
            "ORDER BY created_at DESC", user.id)
        lines = [f"`{i}.` <@{r['user_id']}> · {r['created_at']:%d %b %Y}" for i, r in enumerate(rows, 1)]
        shown, size = [], 0
        for line in lines:
            if size + len(line) > 3300:
                shown.append(f"...and {len(lines) - len(shown)} more")
                break
            shown.append(line)
            size += len(line) + 1
        body = "\n".join(shown) or "Nobody has used this code yet."
        await interaction._ctx.send(
            view=layout(f"## {clean_name(user)}'s referrals: {len(rows)}\n{body}"), allowed_mentions=NO_PING)

    @prefix_command(name="pvp")
    async def pvp_command(interaction):
        await interaction._ctx.send(file=pvp_image())

    g["BETIFY_ALLOWED_COMMANDS"].update({"ttt", "bjpvp", "ward", "sos", "view", "pvp"})

    # Rain winnings lock: every place that checks the tip lock now checks this one too.
    tip_lock = g["_tip_lock_left"]

    async def combined_lock(user_id):
        return max(await tip_lock(user_id), await rain_lock_left(user_id))

    g["_tip_lock_left"] = G["_tip_lock_left"] = combined_lock

    # Player-hosted rains need the recent deposit too.
    casino_bot = g["CasinoBot"]
    original_join = casino_bot.join_rain

    async def join_rain(self, interaction, rain_id):
        problem = await rain_requirement_message(interaction.user.id)
        if problem:
            return await whisper(interaction, problem)
        return await original_join(self, interaction, rain_id)

    casino_bot.join_rain = join_rain

    started = []

    async def on_ready():
        if started:
            return
        started.append(True)
        for _ in range(60):
            if owner.db is not None and getattr(owner.db, "pool", None) is not None:
                break
            await asyncio.sleep(1)
        await tables()
        # Refund games that were cut off by a restart.
        stuck = await owner.db.pool.fetch(
            "SELECT DISTINCT game_id FROM pvp_escrow WHERE created_at < NOW() - INTERVAL '30 seconds'")
        for row in stuck:
            await settle(row["game_id"])
        spawn(rain_scheduler())

    owner.add_listener(on_ready, "on_ready")
