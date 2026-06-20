import discord
import os
from discord.ext import commands
from db.helpers import add_balance, get_or_create_user
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed

class ForceCredit(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="forcecredit", aliases=["fc", "credit"])
    async def forcecredit(self, ctx, member: discord.Member = None, amount: str = None):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        if not member or not amount:
            await ctx.reply(embed=error_embed("Usage: `.forcecredit <@user> <amount>`"))
            return
        try:
            amt = float(amount)
        except:
            await ctx.reply(embed=error_embed("Invalid amount."))
            return
        await get_or_create_user(str(member.id), member.display_name)
        await add_balance(str(member.id), amt)
        await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description=f"✅ Credited **${amt:.2f}** to **{member.display_name}**").set_footer(text=FOOTER))

def setup(bot):
    return ForceCredit(bot)
