import discord
import os
from discord.ext import commands
from db.helpers import get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed

class Code(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="code")
    async def code(self, ctx, action: str = None, code: str = None, amount: str = None):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        if not action or action not in ("create", "delete", "list"):
            await ctx.reply(embed=error_embed("Usage: `.code <create|delete|list> [code] [amount]`"))
            return
        pool = await get_pool()
        async with pool.acquire() as conn:
            if action == "create":
                if not code or not amount:
                    await ctx.reply(embed=error_embed("Usage: `.code create <CODE> <amount>`"))
                    return
                try:
                    amt = float(amount)
                except:
                    await ctx.reply(embed=error_embed("Invalid amount."))
                    return
                await conn.execute("INSERT INTO redeem_codes (code,amount) VALUES ($1,$2) ON CONFLICT DO NOTHING", code.upper(), amt)
                await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description=f"✅ Code `{code.upper()}` created — **${amt:.2f}**").set_footer(text=FOOTER))
            elif action == "delete":
                if not code:
                    await ctx.reply(embed=error_embed("Provide a code."))
                    return
                await conn.execute("DELETE FROM redeem_codes WHERE code=$1", code.upper())
                await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description=f"✅ Code `{code.upper()}` deleted.").set_footer(text=FOOTER))
            elif action == "list":
                rows = await conn.fetch("SELECT code,amount,uses_left FROM redeem_codes ORDER BY created_at DESC LIMIT 20")
                if not rows:
                    await ctx.reply("No active codes.")
                    return
                lines = [f"`{r['code']}` — ${float(r['amount']):.2f} ({r['uses_left']} uses)" for r in rows]
                await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, title="🎫 Redeem Codes", description="\n".join(lines)).set_footer(text=FOOTER))

def setup(bot):
    return Code(bot)
