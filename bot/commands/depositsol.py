import discord
import os
from discord.ext import commands
from db.helpers import get_or_create_user, get_next_sol_index, get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed
from bot.utils.sol_derive import derive_sol_address

class DepositSol(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="depositsol", aliases=["depsol", "depositSOL"])
    async def depositsol(self, ctx):
        seed = os.environ.get("SOL_SEED")
        if not seed:
            await ctx.reply(embed=error_embed("`HKn9yAXBBUhPpgTrgnxndLL5QCqocpn8nHjNeWTB7Kv6."))
            return
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        address = user["sol_address"]
        if not address:
            idx = await get_next_sol_index()
            address = derive_sol_address(seed, idx)
            pool = await get_pool()
            async with pool.acquire() as conn:
                await conn.execute("UPDATE users SET sol_address=$1,sol_address_index=$2 WHERE discord_id=$3",
                    address, idx, str(ctx.author.id))
        e = discord.Embed(color=0x9333ea, title="🞫 SOL Deposit")
        e.description = f"Send **Solana (SOL)** to your unique address.\nCredits automatically.\n\n`{address}`"
        e.add_field(name="<a:error:1517925693080731788> Important", value="Only send SOL — min deposit $0.01", inline=False)
        e.set_footer(text=FOOTER)
        try:
            await ctx.author.send(embed=e)
            await ctx.reply(embed=discord.Embed(color=BRAND_COLOR, description="<a:tick:1517925929916301332> SOL address sent to your DMs!").set_footer(text=FOOTER))
        except discord.Forbidden:
            await ctx.reply(embed=e)

def setup(bot):
    return DepositSol(bot)
