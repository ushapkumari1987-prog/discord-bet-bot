import discord
import random
from discord.ext import commands
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel
from bot.utils.win_announce import announce_result

class Flip(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="flip", aliases=["cf", "coinflip", "coin"])
    async def flip(self, ctx, amount: str = None, side: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount or not side or side.lower() not in ("heads", "tails", "h", "t"):
            await ctx.reply(embed=error_embed("Usage: `$flip <amount> <heads|tails>`"))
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
        pick = "heads" if side.lower() in ("heads", "h") else "tails"
        await subtract_balance(str(ctx.author.id), bet)
        force = await should_force_lose(str(ctx.author.id), bet)
        result = ("tails" if pick == "heads" else "heads") if force else random.choice(["heads", "tails"])
        won = pick == result
        win_amt = round(bet * 1.95, 2)
        if won:
            await add_balance(str(ctx.author.id), win_amt)
            await house_loses(win_amt - bet)
        else:
            await house_wins(bet)
        await record_bet(str(ctx.author.id), ctx.author.display_name, "flip", bet, win_amt if won else 0, "win" if won else "lose", 1.95 if won else 0)
        e = discord.Embed(color=WIN_COLOR if won else LOSE_COLOR, title="🪙 Coin Flip")
        e.description = f"Landed **{result.upper()}** | Picked **{pick.upper()}**\n{'Won' if won else 'Lost'} **${win_amt if won else bet:.2f}**"
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)
        if won:
            await announce_result(ctx.guild, ctx.author.display_name, "flip", bet, win_amt, True)

def setup(bot):
    return Flip(bot)
