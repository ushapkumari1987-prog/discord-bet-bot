import discord
from discord.ext import commands
from db.helpers import get_pool, add_balance, get_or_create_user
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed

class Redeem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="redeem")
    async def redeem(self, ctx, code: str = None):
        if not code:
            await ctx.reply(embed=error_embed("Usage: `$redeem <code>`"))
            return
        await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        pool = await get_pool()
        async with pool.acquire() as conn:
            rc = await conn.fetchrow("SELECT * FROM redeem_codes WHERE code=$1 AND uses_left>0", code.upper())
            if not rc:
                await ctx.reply(embed=error_embed("Invalid or expired code."))
                return
            used = await conn.fetchrow("SELECT id FROM redeem_uses WHERE code=$1 AND discord_id=$2", code.upper(), str(ctx.author.id))
            if used:
                await ctx.reply(embed=error_embed("You already used this code."))
                return
            amt = float(rc["amount"])
            await add_balance(str(ctx.author.id), amt)
            await conn.execute("UPDATE redeem_codes SET uses_left=uses_left-1 WHERE code=$1", code.upper())
            await conn.execute("INSERT INTO redeem_uses (code,discord_id) VALUES ($1,$2)", code.upper(), str(ctx.author.id))
        e = discord.Embed(color=BRAND_COLOR, title="<a:stolen_emoji_blaze:1518033866412003550> Redeemed!")
        e.description = f"**${amt:.2f}** added to your balance!"
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Redeem(bot)
