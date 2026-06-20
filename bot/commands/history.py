import discord
from discord.ext import commands
from db.helpers import get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER

class History(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="history", aliases=["hist", "bets"])
    async def history(self, ctx):
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT game,bet_amount,win_amount,outcome FROM bets WHERE discord_id=$1 AND game!='daily' ORDER BY created_at DESC LIMIT 10",
                str(ctx.author.id))
        if not rows:
            await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description="No bets yet.").set_footer(text=FOOTER))
            return
        lines = []
        for r in rows:
            icon = "✅" if r["outcome"] == "win" else "❌"
            lines.append(f"{icon} **{r['game'].upper()}** — Bet ${float(r['bet_amount']):.2f} → ${float(r['win_amount']):.2f}")
        e = discord.Embed(color=BRAND_COLOR, title="📜 Last 10 Bets", description="\n".join(lines))
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return History(bot)
