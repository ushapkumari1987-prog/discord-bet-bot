import discord
import random
from discord.ext import commands
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel

class Limbo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="limbo")
    async def limbo(self, ctx, amount: str = None, target: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount or not target:
            await ctx.reply(embed=error_embed("Usage: `$limbo <amount> <multiplier>`"))
            return
        try:
            tm = float(target)
        except:
            await ctx.reply(embed=error_embed("Invalid multiplier."))
            return
        if tm < 1.01 or tm > 1000000:
            await ctx.reply(embed=error_embed("Multiplier: 1.01x – 1,000,000x"))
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
        win_p = (1 - 0.03) / tm
        won = False if force else (random.random() < win_p)
        win_amt = round(bet * tm, 2)
        if won:
            await add_balance(str(ctx.author.id), win_amt)
            await house_loses(win_amt - bet)
        else:
            await house_wins(bet)
        await record_bet(str(ctx.author.id), ctx.author.display_name, "limbo", bet, win_amt if won else 0, "win" if won else "lose", tm if won else 0)
        result = round(random.uniform(tm, tm * 1.5), 2) if won else round(random.uniform(1.0, tm * 0.99), 2)
        e = discord.Embed(color=WIN_COLOR if won else LOSE_COLOR, title="🚀 Limbo")
        e.description = f"Result: **{result:.2f}x** | Target: **{tm:.2f}x**\n{'Won' if won else 'Lost'} **${win_amt if won else bet:.2f}**"
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Limbo(bot)
