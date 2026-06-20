import discord
from discord.ext import commands
from db.helpers import get_or_create_user
from bot.utils.embeds import BRAND_COLOR, FOOTER

class Balance(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="balance", aliases=["bal", "wallet", "w"])
    async def balance(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        user = await get_or_create_user(str(target.id), target.display_name)
        e = discord.Embed(color=BRAND_COLOR, title=f"💰 {target.display_name}'s Wallet")
        e.add_field(name="Balance", value=f"**${float(user['balance']):.2f}**", inline=True)
        e.add_field(name="Total Wagered", value=f"**${float(user['total_wagered']):.2f}**", inline=True)
        e.add_field(name="Games Played", value=f"**{user['games_played']}**", inline=True)
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Balance(bot)
