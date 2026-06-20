import discord
from discord.ext import commands
from db.helpers import get_house
from bot.utils.embeds import BRAND_COLOR, FOOTER

class House(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="house")
    async def house(self, ctx):
        h = await get_house()
        e = discord.Embed(color=BRAND_COLOR, title="<:stolen_emoji_blaze:1518037305074647193> House Balance")
        e.description = f"**${float(h['balance']):.2f}** accumulated from player losses."
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return House(bot)
