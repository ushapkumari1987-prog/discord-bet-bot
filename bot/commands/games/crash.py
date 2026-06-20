import discord
import random
import asyncio
from discord.ext import commands
from discord.ui import View, Button
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, BRAND_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel

class Crash(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="crash")
    async def crash(self, ctx, amount: str = None, auto_co: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount:
            await ctx.reply(embed=error_embed("Usage: `$crash <amount> [auto_cashout_mult]`"))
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
        auto = None
        if auto_co:
            try:
                auto = float(auto_co)
            except:
                pass
        await subtract_balance(str(ctx.author.id), bet)
        force = await should_force_lose(str(ctx.author.id), bet)
        crash_at = 1.0 if force else max(1.01, round(random.expovariate(0.5) + 1.0, 2))

        if auto and auto <= crash_at and not force:
            payout = round(bet * auto, 2)
            await add_balance(str(ctx.author.id), payout)
            await house_loses(payout - bet)
            await record_bet(str(ctx.author.id), ctx.author.display_name, "crash", bet, payout, "win", auto)
            e = discord.Embed(color=WIN_COLOR, title="🚀 Crash — Auto Cashed Out!")
            e.description = f"Crashed at **{crash_at:.2f}x** | Auto at **{auto:.2f}x**\n**${bet:.2f}** → **${payout:.2f}**"
            e.set_footer(text=FOOTER)
            await ctx.reply(embed=e)
            return

        cashed = {"val": False, "mult": 1.0}
        view = View(timeout=40)
        btn = Button(label="🚀 Cash Out (1.00x)", style=discord.ButtonStyle.success)
        async def btn_cb(interaction):
            if interaction.user.id != ctx.author.id:
                return await interaction.response.defer()
            cashed["val"] = True
            cashed["mult"] = mult
            await interaction.response.defer()
        btn.callback = btn_cb
        view.add_item(btn)

        e = discord.Embed(color=BRAND_COLOR, title="🚀 Crash")
        e.description = f"Bet: **${bet:.2f}** | Auto: {f'{auto:.2f}x' if auto else 'None'}\n⏳ Launching..."
        e.set_footer(text=FOOTER)
        msg = await ctx.reply(embed=e, view=view)

        mult = 1.0
        for _ in range(80):
            await asyncio.sleep(0.4)
            mult = round(mult * 1.06, 2)
            if cashed["val"] or mult >= crash_at:
                break
            btn.label = f"🚀 Cash Out ({mult:.2f}x)"
            e.description = f"Bet: **${bet:.2f}** | **{mult:.2f}x** 🚀"
            try:
                await msg.edit(embed=e, view=view)
            except:
                break

        uid = str(ctx.author.id)
        if cashed["val"] and not force:
            cm = cashed["mult"]
            payout = round(bet * cm, 2)
            await add_balance(uid, payout)
            await house_loses(payout - bet)
            await record_bet(uid, ctx.author.display_name, "crash", bet, payout, "win", cm)
            e2 = discord.Embed(color=WIN_COLOR, title="🚀 Crash — Cashed Out!")
            e2.description = f"Crashed at **{crash_at:.2f}x** | Cashed at **{cm:.2f}x**\n**${bet:.2f}** → **${payout:.2f}**"
        else:
            await house_wins(bet)
            await record_bet(ud, ctx.author.display_name, "crash", bet, 0, "lose", 0)
            e2 = discord.Embed(color=LOSE_COLOR, title=f"💥 Crash — Busted at {crash_at:.2f}x!")
            e2.description = f"Lost **${bet:.2f}**"
        e2.set_footer(text=FOOTER)
        try:
            await msg.edit(embed=e2, view=None)
        except:
            await ctx.reply(embed=e2)

def setup(bot):
    return Crash(bot)
