import discord
import random
from discord.ext import commands
from discord.ui import View, Button
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, BRAND_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel

RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["♠", "♥", "♦", "♣"]

def card_val(r):
    return RANKS.index(r) + 1

def rcard():
    return (random.choice(RANKS), random.choice(SUITS))

def cstr(c):
    return f"**{c[0]}{c[1]}**"

active_hilo = {}

class HiLo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="hilo")
    async def hilo(self, ctx, amount: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount:
            await ctx.reply(embed=error_embed("Usage: `$hilo <amount>`"))
            return
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        bal = float(user["balance"])
        bet = parse_bet(amount, bal)
        if not bet or bet < MIN_BET or bet > MAX_BET:
            await ctx.reply(embed=error_embed(f"Bet ${MIN_BET:.2f}–${MAX_BET:.0f}"))
            return
        if bet > bal:
            await ctx.reply(embed=error_embed("Insufficient balance."))
            return
        if str(ctx.author.id) in active_hilo:
            await ctx.reply(embed=error_embed("Finish your current Hi-Lo game first!"))
            return
        await subtract_balance(str(ctx.author.id), bet)
        force = await should_force_lose(str(ctx.author.id), bet)
        card = rcard()
        game = {"uid": ctx.author.id, "bet": bet, "card": card, "mult": 1.0, "round": 0, "force": force, "msg": None}
        active_hilo[str(ctx.author.id)] = game

        def _view(g):
            v = View(timeout=120)
            hi = Button(label="⬆️ Higher", style=discord.ButtonStyle.primary)
            lo = Button(label="⬇️ Lower", style=discord.ButtonStyle.danger)
            co = Button(label=f"💰 Cash Out ${g['bet'] * g['mult']:.2f}", style=discord.ButtonStyle.success, disabled=g["round"] == 0)
            async def hi_cb(i):
                await _pick(i, "hi")
            async def lo_cb(i):
                await _pick(i, "lo")
            async def co_cb(i):
                await _cashout(i)
            hi.callback = hi_cb
            lo.callback = lo_cb
            co.callback = co_cb
            v.add_item(hi)
            v.add_item(lo)
            v.add_item(co)
            return v

        async def _pick(interaction, pick):
            if interaction.user.id != game["uid"]:
                return await interaction.response.defer()
            await interaction.response.defer()
            g = active_hilo.get(str(ctx.author.id))
            if not g:
                return
            nc = rcard()
            ov = card_val(g["card"][0])
            nv = card_val(nc[0])
            won = (pick == "hi" and nv > ov) or (pick == "lo" and nv < ov)
            if g["force"] and g["round"] == 0:
                won = False
            g["card"] = nc
            g["round"] += 1
            uid = str(ctx.author.id)
            if won:
                g["mult"] = round(g["mult"] * 1.5, 2)
                e = discord.Embed(color=BRAND_COLOR, title="🃏 Hi-Lo")
                e.description = f"Card: {cstr(nc)} | Mult: **{g['mult']:.2f}x** | Round {g['round']}"
                e.set_footer(text=FOOTER)
                await g["msg"].edit(embed=e, view=_view(g))
            else:
                active_hilo.pop(uid, None)
                await house_wins(g["bet"])
                await record_bet(uid, interaction.user.display_name, "hilo", g["bet"], 0, "lose", 0)
                e = discord.Embed(color=LOSE_COLOR, title="🃏 Hi-Lo — Wrong!")
                e.description = f"Card: {cstr(nc)} | Lost **${g['bet']:.2f}**"
                e.set_footer(text=FOOTER)
                await g["msg"].edit(embed=e, view=None)

        async def _cashout(interaction):
            if interaction.user.id != game["uid"]:
                return await interaction.response.defer()
            await interaction.response.defer()
            g = active_hilo.pop(str(ctx.author.id), None)
            if not g:
                return
            payout = round(g["bet"] * g["mult"], 2)
            await add_balance(str(ctx.author.id), payout)
            await house_loses(payout - g["bet"])
            await record_bet(str(ctx.author.id), interaction.user.display_name, "hilo", g["bet"], payout, "win", g["mult"])
            e = discord.Embed(color=WIN_COLOR, title="🃏 Hi-Lo — Cashed Out!")
            e.description = f"**${g['bet']:.2f}** → **${payout:.2f}** ({g['mult']:.2f}x)"
            e.set_footer(text=FOOTER)
            await g["msg"].edit(embed=e, view=None)

        e = discord.Embed(color=BRAND_COLOR, title="🃏 Hi-Lo")
        e.description = f"Card: {cstr(card)} | Bet: **${bet:.2f}**\nWill the next card be Higher or Lower?"
        e.set_footer(text=FOOTER)
        msg = await ctx.reply(embed=e, view=_view(game))
        game["msg"] = msg

def setup(bot):
    return HiLo(bot)
