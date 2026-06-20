import discord
import os
from discord.ext import commands
from bot.utils.embeds import BRAND_COLOR, FOOTER

class Setup(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="setup")
    async def setup(self, ctx):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        def chk(key):
            return "✅" if os.environ.get(key) else "❌ NOT SET"
        e = discord.Embed(color=BRAND_COLOR, title="⚙️ ZeTher Setup Status")
        for key in ("DISCORD_TOKEN", "DATABASE_URL", "LTC_XPUB", "LTC_ADDRESS", "LTC_XPRIV", "SOL_SEED", "OWNER_ID"):
            e.add_field(name=key, value=chk(key), inline=True)
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Setup(bot)
