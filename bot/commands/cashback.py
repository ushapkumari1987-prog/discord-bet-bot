import discord
from discord.ext import commands
from db.helpers import get_pool, add_balance
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed

RATE = 0.005

class Cashback(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="cashback", aliases=["cb"])
    async def cashback(self, ctx):
        pool = await get_pool()
        async with pool.acquire() as conn:
            user = await conn.fetchrow("SELECT total_wagered,cashback_earned FROM users WHERE discord_id=$1", str(ctx.author.id))
            if not user:
                await ctx.reply(embed=error_embed("No account. Play a game first!"))
                return
            wagered = float(user["total_wagered"])
            earned = float(user["cashback_earned"])
            avail = round(wagered * RATE - earned, 2)
            if avail < 0.01:
                await ctx.reply(embed=error_embed(f"No cashback yet. (0.5% of wagers — wager more!)"))
                return
            await add_balance(str(ctx.author.id), avail)
            await conn.execute("UPDATE users SET cashback_earned=cashback_earned+$1 WHERE discord_id=$2", avail, str(ctx.author.id))
        e = discord.Embed(color=BRAND_COLOR, title="💵 Cashback!")
        e.description = f"Claimed **${avail:.2f}** (0.5% of ${wagered:.2f} wagered)"
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Cashback(bot)
