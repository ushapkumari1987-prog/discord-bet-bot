import discord
from discord.ext import commands
from bot.utils.embeds import BRAND_COLOR, FOOTER

class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help", aliases=["commands"])
    async def help_cmd(self, ctx):
        e = discord.Embed(color=BRAND_COLOR, title="🎰  ZeTher Casino — Commands")
        e.add_field(name="💰 Economy", inline=False, value=(
            "`$balance` `$deposit` `$depositsol` `$withdraw <coin> <amt> <addr>`\n"
            "`$tip <@user> <amt>` `$daily` `$cashback` `$redeem <code>` `$affiliate`"))
        e.add_field(name="🎮 Games", inline=False, value=(
            "`$dice <amt> <over|under>` `$flip <amt> <h|t>`\n"
            "`$limbo <amt> <mult>` `$mines <amt> <1-24>`\n"
            "`$hilo <amt>` `$blackjack <amt>` `$crash <amt>`\n"
            "`$roulette <amt> <red|black|green|0-36>`\n"
            "`$tower <amt> [easy|medium|hard|expert|master]`"))
        e.add_field(name="📈 Info", inline=False, value=(
            "`$stats [@user]` `$history` `$rank` `$leaderboard` `$house`"))
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Help(bot)
