import discord
from discord.ext import commands
from db.helpers import get_or_create_user, subtract_balance, add_balance
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed, parse_bet, MIN_BET

class Tip(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="tip")
    async def tip(self, ctx, member: discord.Member = None, amount: str = None):
        if not member or not amount:
            await ctx.reply(embed=error_embed("Usage: `$tip <@user> <amount>`"))
            return
        if member.id == ctx.author.id:
            await ctx.reply(embed=error_embed("You can't tip yourself."))
            return
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        bal = float(user["balance"])
        bet = parse_bet(amount, bal)
        if not bet or bet < MIN_BET:
            await ctx.reply(embed=error_embed(f"Min tip ${MIN_BET:.2f}"))
            return
        if bet > bal:
            await ctx.reply(embed=error_embed("Insufficient balance."))
            return
        await subtract_balance(str(ctx.author.id), bet)
        await get_or_create_user(str(member.id), member.display_name)
        await add_balance(str(member.id), bet)
        e = discord.Embed(color=BRAND_COLOR, title="<:stolen_emoji_blaze:1517931605270724791> Tip Sent!")
        e.description = f"**{ctx.author.display_name}** ➠ **{member.display_name}** — **${bet:.2f}**"
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Tip(bot)
