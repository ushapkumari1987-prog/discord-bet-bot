import discord
import os
from discord.ext import commands
from db.helpers import get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed

class AllowWithdraw(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="allowwithdraw")
    async def allowwithdraw(self, ctx, member: discord.Member = None, state: str = None):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        if not member or state not in ("on", "off"):
            await ctx.reply(embed=error_embed("Usage: `.allowwithdraw <@user> <on|off>`"))
            return
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("UPDATE users SET withdraw_allowed=$1 WHERE discord_id=$2", state == "on", str(member.id))
        await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description=f"Withdrawals for **{member.display_name}**: **{'enabled' if state == 'on' else 'disabled'}**").set_footer(text=FOOTER))

def setup(bot):
    return AllowWithdraw(bot)
