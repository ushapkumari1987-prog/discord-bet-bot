import discord
from discord.ext import commands
from bot.utils.embeds import BRAND_COLOR, FOOTER


class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help", aliases=["commands"])
    async def help_cmd(self, ctx):

        e = discord.Embed(
            color=BRAND_COLOR,
            title="🎰 Thundernight Casino — Commands"
        )

        e.add_field(
            name="<:stolen_emoji_blaze:1518037305074647193> Economy",
            inline=False,
            value=(
                "<:stolen_emoji_blaze:1517931605270724791> $balance • $bal • $w\n"
                "<:stolen_emoji_blaze:1517930448477749460> $deposit • $depositsol\n"
                "<:stolen_emoji_blaze:1517930127114240081> $withdraw\n"
                "<:stolen_emoji_blaze:1518033701840224376> $tip\n"
                "<:stolen_emoji_blaze:1517931133487022191> $daily • $redeem • $cashback"
            )
        )

        e.add_field(
            name="🎮 Games",
            inline=False,
            value=(
                "<a:stolen_emoji_blaze:1518037140049629205> $dice • $d\n"
                "<:stolen_emoji_blaze:1517930592228999210> $cf • $flip\n"
                "<:stolen_emoji_blaze:1518033701840224376> $limbo\n"
                "<:stolen_emoji_blaze:1517931036351270973> $mines\n"
                "<:cards:1518121365142507580> $hilo\n"
                "<a:stolen_emoji_blaze:1518034488913952910> $roulette • $r • $rou\n"
                "<a:cards:1518121390358663309> $blackjack • $bj\n"
                "<:Twin_Towers:1518122029226922047> $tower"
            )
        )

        e.add_field(
            name="📈 Info",
            inline=False,
            value=(
                "<:stolen_emoji_blaze:1517930908320137397> $stats\n"
                "<a:stolen_emoji_blaze:1518037120420286615> $history\n"
                "<:stolen_emoji_blaze:1517931605270724791> $rank\n"
                "<a:stolen_emoji_blaze:1518034488913952910> $leaderboard"
            )
        )

        e.set_footer(text=FOOTER)

        await ctx.reply(embed=e)


def setup(bot):
    return Help(bot)
