import discord
import os
from discord.ext import commands
from db.helpers import get_house
from bot.utils.embeds import BRAND_COLOR, FOOTER

class WithdrawHouse(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="withdrawhouse", aliases=["whouse", "housebal"])
    async def withdrawhouse(self, ctx):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        h = await get_house()
        e = discord.Embed(color=BRAND_COLOR, title="🏰 House Balance (DB)")
        e.description = f"Accumulated house profit: **${float(h['balance']):.2f}**\nThis is the internal ledger — use `.ownerbal` for real on-chain crypto."
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return WithdrawHouse(bot)
