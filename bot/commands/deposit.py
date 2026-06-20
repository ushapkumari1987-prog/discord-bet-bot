import discord
import os
from discord.ext import commands
from db.helpers import get_or_create_user, get_next_ltc_index, get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed
from bot.utils.ltc_derive import derive_ltc_address

class Deposit(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="deposit", aliases=["dep"])
    async def deposit(self, ctx):
        xpub = os.environ.get("LTC_XPUB")
        if not xpub:
            await ctx.reply(embed=error_embed("`LTC_XPUB` not configured."))
            return
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        address = user["ltc_address"]
        if not address:
            idx = await get_next_ltc_index()
            address = derive_ltc_address(xpub, idx)
            pool = await get_pool()
            async with pool.acquire() as conn:
                await conn.execute("UPDATE users SET ltc_address=$1,address_index=$2 WHERE discord_id=$3",
                    address, idx, str(ctx.author.id))
        e = discord.Embed(color=BRAND_COLOR, title="🔵 LTC Deposit")
        e.description = f"Send **Litecoin (LTC)** to your unique address.\nCredits automatically after 1 confirmation.\n\n`{address}`"
        e.add_field(name="⚠️ Important", value="Only send LTC — min deposit $1.00", inline=False)
        e.set_footer(text=FOOTER)
        try:
            await ctx.author.send(embed=e)
            await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description="✅ Deposit address sent to your DMs!").set_footer(text=FOOTER))
        except discord.Forbidden:
            await ctx.reply(embed=e)

def setup(bot):
    return Deposit(bot)
