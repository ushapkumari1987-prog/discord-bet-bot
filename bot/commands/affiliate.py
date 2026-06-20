import discord
import random
import string
from discord.ext import commands
from db.helpers import get_pool, get_or_create_user
from bot.utils.embeds import BRAND_COLOR, FOOTER

class Affiliate(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="affiliate", aliases=["aff", "ref", "referral"])
    async def affiliate(self, ctx):
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        code = user["affiliate_code"]
        pool = await get_pool()
        if not code:
            code = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
            async with pool.acquire() as conn:
                await conn.execute("UPDATE users SET affiliate_code=$1 WHERE discord_id=$2", code, str(ctx.author.id))
        async with pool.acquire() as conn:
            count = await conn.fetchval("SELECT COUNT(*) FROM users WHERE referred_by=$1", str(ctx.author.id))
        e = discord.Embed(color=BRAND_COLOR, title="🤝 Affiliate Program")
        e.add_field(name="Your Code", value=f"`{code}`", inline=True)
        e.add_field(name="Referrals", value=str(count), inline=True)
        e.add_field(name="How it works", value="Share your code. Others redeem it with `$redeem <code>` to get a bonus!", inline=False)
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Affiliate(bot)
