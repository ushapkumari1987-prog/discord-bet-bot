import discord
import os
from discord.ext import commands
from db.helpers import get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER

class ResetStats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="resetstats")
    async def resetstats(self, ctx, member: discord.Member = None):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        pool = await get_pool()
        async with pool.acquire() as conn:
            if member:
                await conn.execute("UPDATE users SET total_wagered=0,total_won=0,total_lost=0,games_played=0 WHERE discord_id=$1", str(member.id))
                msg = f"Reset stats for **{member.display_name}**"
            else:
                await conn.execute("UPDATE users SET total_wagered=0,total_won=0,total_lost=0,games_played=0")
                msg = "Reset stats for **all users**"
        await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description=f"✅ {msg}").set_footer(text=FOOTER))

def setup(bot):
    return ResetStats(bot)
