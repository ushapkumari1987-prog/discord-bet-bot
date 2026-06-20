import discord
from discord.ext import commands
from db.helpers import get_or_create_user
from bot.utils.embeds import BRAND_COLOR, FOOTER

class Stats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="stats", aliases=["profile"])
    async def stats(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        user = await get_or_create_user(str(target.id), target.display_name)
        net = float(user["total_won"]) - float(user["total_lost"])
        e = discord.Embed(color=BRAND_COLOR, title=f"<:stolen_emoji_blaze:1518033701840224376> {target.display_name}'s Stats")
        e.add_field(name="Balance", value=f"${float(user['balance']):.2f}", inline=True)
        e.add_field(name="Wagered", value=f"${float(user['total_wagered']):.2f}", inline=True)
        e.add_field(name="Games", value=str(user["games_played"]), inline=True)
        e.add_field(name="Total Won", value=f"${float(user['total_won']):.2f}", inline=True)
        e.add_field(name="Total Lost", value=f"${float(user['total_lost']):.2f}", inline=True)
        e.add_field(name="Net P&L", value=f"{'+'if net >= 0 else ''}{net:.2f}", inline=True)
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Stats(bot)
