import discord
import io
from discord.ext import commands
from db.helpers import get_top_by_balance, get_top_by_wagered
from bot.utils.image_leaderboard import generate_leaderboard_gif

class Leaderboard(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="leaderboard", aliases=["lb", "top"])
    async def leaderboard(self, ctx):
        top_bal = await get_top_by_balance(5)
        top_wag = await get_top_by_wagered(5)
        gif = await generate_leaderboard_gif(top_bal, top_wag)
        file = discord.File(io.BytesIO(gif), filename="leaderboard.gif")
        try:
            await ctx.message.delete()
        except Exception:
            pass
        await ctx.channel.send(file=file)

def setup(bot):
    return Leaderboard(bot)
