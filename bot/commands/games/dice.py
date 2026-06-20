import discord
import random
from discord.ext import commands
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel
from bot.utils.win_announce import announce_result

class Dice(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="dice", aliases=["d", "roll"])
    async def dice(self, ctx, amount: str = None, side: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount or not side or side.lower() not in ("over", "under"):
            await ctx.reply(embed=error_embed("Usage: `$dice <amount> <over|under>`"))
            return
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        bal = float(user["balance"])
        bet = parse_bet(amount, bal)
        if not bet or bet < MIN_BET or bet > MAX_BET:
            await ctx.reply(embed=error_embed(f"Bet must be ${MIN_BET:.2f}–${MAX_BET:.0f}"))
            return
        if bet > bal:
            await ctx.reply(embed=error_embed("Insufficient balance."))
            return
        side = side.lower()
        await subtract_balance(str(ctx.author.id), bet)
        force = await should_force_lose(str(ctx.author.id), bet)
        if force:
            roll = random.randint(4, 6) if side == "under" else random.randint(1, 3)
        else:
            roll = random.randint(1, 6)
        won = (side == "over" and roll > 3) or (side == "under" and roll <= 3)
        win_amt = round(bet * 1.95, 2)
        if won:
            await add_balance(str(ctx.author.id), win_amt)
            await house_loses(win_amt - bet)
        else:
            await house_wins(bet)
        await record_bet(str(ctx.author.id), ctx.author.display_name, "dice", bet, win_amt if won else 0, "win" if won else "lose", 1.95 if won else 0)
        faces = ["", "⚀", "⚁", "⚂", "⚃", "⚄", "⚅"]
        e = discord.Embed(color=WIN_COLOR if won else LOSE_COLOR, title="🎲 Dice")
        e.description = f"{faces[roll]} Rolled **{roll}** | Picked **{side.upper()}**\n{'Won' if won else 'Lost'} **${win_amt if won else bet:.2f}**"
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)
        if won:
            await announce_result(ctx.guild, ctx.author.display_name, "dice", bet, win_amt, True)

def setup(bot):
    return Dice(bot)
