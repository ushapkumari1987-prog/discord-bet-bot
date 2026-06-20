import discord
import random
from discord.ext import commands
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel

RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
BLACK = {2, 4, 6, 8, 10, 11, 13, 15, 17, 20, 22, 24, 26, 28, 29, 31, 33, 35}
ICONS = {"red": "🔴", "black": "⚫", "green": "🟢"}

class Roulette(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="roulette", aliases=["rou", "r"])
    async def roulette(self, ctx, amount: str = None, bet_on: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount or not bet_on:
            await ctx.reply(embed=error_embed("Usage: `$roulette <amount> <red|black|green|0-36>`"))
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
        await subtract_balance(str(ctx.author.id), bet)
        force = await should_force_lose(str(ctx.author.id), bet)
        b = bet_on.lower()
        spin = 0 if (force and b in ("red", "black")) else random.randint(0, 36)
        nc = "green" if spin == 0 else ("red" if spin in RED else "black")
        if b in ("red", "black", "green"):
            won = (b == nc) and not force
            mult = 14.0 if b == "green" else 2.0
        else:
            try:
                n = int(b)
            except:
                await ctx.reply(embed=error_embed("Bet red/black/green or 0-36."))
                return
            if n < 0 or n > 36:
                await ctx.reply(embed=error_embed("Number 0-36."))
                return
            won = (n == spin) and not force
            mult = 35.0
        win_amt = round(bet * mult, 2)
        if won:
            await add_balance(str(ctx.author.id), win_amt)
            await house_loses(win_amt - bet)
        else:
            await house_wins(bet)
        await record_bet(str(ctx.author.id), ctx.author.display_name, "roulette", bet, win_amt if won else 0, "win" if won else "lose", mult if won else 0, f"spin:{spin}")
        e = discord.Embed(color=WIN_COLOR if won else LOSE_COLOR, title=f"🎡 Roulette — {ICONS[nc]} {spin}")
        e.description = f"Bet **{b}** | Result {ICONS[nc]} **{spin}**\n{'Won' if won else 'Lost'} **${win_amt if won else bet:.2f}**"
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Roulette(bot)
