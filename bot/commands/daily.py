import discord
from datetime import datetime, timezone, timedelta
from discord.ext import commands
from db.helpers import get_or_create_user, add_balance, get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed

class Daily(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="daily")
    async def daily(self, ctx):
        await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT created_at FROM bets WHERE discord_id=$0.10 AND game='daily' ORDER BY created_at DESC LIMIT 1",
                str(ctx.author.id))
            now = datetime.now(timezone.utc)
            if row:
                last = row["created_at"]
                if last.tzinfo is None:
                    last = last.replace(tzinfo=timezone.utc)
                diff = now - last
                if diff < timedelta(hours=24):
                    rem = timedelta(hours=24) - diff
                    h = int(rem.total_seconds() // 3600)
                    m = int((rem.total_seconds() % 3600) // 60)
                    await ctx.reply(embed=error_embed(f"Come back in **{h}h {m}m**!"))
                    return
            await add_balance(str(ctx.author.id), 0.10)
            await conn.execute(
                "INSERT INTO bets (discord_id,username,game,bet_amount,win_amount,outcome,multiplier) VALUES ($1,$2,'daily',0,1,'win',0)",
                str(ctx.author.id), ctx.author.display_name)
        e = discord.Embed(color=BRAND_COLOR, title="🎁 Daily Claimed!")
        e.description = "You got **$
        0.10**! Come back tomorrow."
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Daily(bot)
