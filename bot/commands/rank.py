import discord
from discord.ext import commands
from db.helpers import get_pool, get_or_create_user
from bot.utils.embeds import BRAND_COLOR, FOOTER

class Rank(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="rank")
    async def rank(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        await get_or_create_user(str(target.id), target.display_name)
        pool = await get_pool()
        async with pool.acquire() as conn:
            rank = await conn.fetchval(
                "SELECT COUNT(*)+1 FROM users WHERE balance>(SELECT balance FROM users WHERE discord_id=$1)",
                str(target.id))
            user = await conn.fetchrow("SELECT balance,total_wagered FROM users WHERE discord_id=$1", str(target.id))
        e = discord.Embed(color=BRAND_COLOR, title=f" {target.display_name}'s Rank")
        e.add_field(name="<a:stolen_emoji_blaze:1518034488913952910> Rank", value=f"**#{rank}**", inline=True)
        e.add_field(name="<:stolen_emoji_blaze:1517931605270724791> Balance", value=f"**${float(user['balance']):.2f}**", inline=True)
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Rank(bot)
