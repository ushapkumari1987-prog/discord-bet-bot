import discord
from discord.ext import commands
from bot.utils.embeds import BRAND_COLOR, FOOTER

class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help", aliases=["commands"])
    async def help_cmd(self, ctx):
        e = discord.Embed(color=BRAND_COLOR, title="🎰  Thundernight Casino — Commands")
        e.add_field(name="<:stolen_emoji_blaze:1518037305074647193> Economy", inline=False, value=(
            "<:stolen_emoji_blaze:1517931605270724791> $balance • $bal • $w
<:stolen_emoji_blaze:1517930448477749460> $deposit • $depositsol
<:stolen_emoji_blaze:1517930127114240081> $withdraw 
<:stolen_emoji_blaze:1518033701840224376> $tip
<:stolen_emoji_blaze:1517931133487022191> $Daily • $ redeem • $cashback"))
        e.add_field(name="🎮 Games", inline=False, value=((<a:stolen_emoji_blaze:1518037140049629205> $dice • $d 
<:stolen_emoji_blaze:1517930592228999210> $cf • $flip 
<:stolen_emoji_blaze:1518033701840224376> $limbo 
<:stolen_emoji_blaze:1517931036351270973> $mines
<:cards:1518121365142507580> $hilo 
<a:stolen_emoji_blaze:1518034488913952910> $roulette • $r • $rou 
<a:cards:1518121390358663309> $blackjack • $bj
<:Twin_Towers:1518122029226922047> $limbo))
        e.add_field(name="📈 Info", inline=False, value=(
            "<:stolen_emoji_blaze:1517930908320137397> $stats 
<a:stolen_emoji_blaze:1518037120420286615> $history 
<:stolen_emoji_blaze:1517931605270724791> $rank 
<a:stolen_emoji_blaze:1518034488913952910> $leaderboard"))
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Help(bot)
