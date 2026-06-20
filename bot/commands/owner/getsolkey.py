import discord
import os
import asyncio
from discord.ext import commands
from db.helpers import get_pool
from bot.utils.sol_derive import derive_sol_private
from bot.utils.embeds import error_embed

class GetSolKey(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="getsolkey", aliases=["solkey"])
    async def getsolkey(self, ctx):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        seed = os.environ.get("SOL_SEED")
        if not seed:
            await ctx.reply(embed=error_embed("`SOL_SEED` not set in .env"))
            return
        pool = await get_pool()
        async with pool.acquire() as conn:
            users = await conn.fetch("SELECT username,sol_address,sol_address_index FROM users WHERE sol_address IS NOT NULL")
        if not users:
            await ctx.reply("No SOL addresses assigned yet.")
            return
        lines = ["**🔑 SOL Private Keys — DELETE AFTER USE**\n"]
        for u in users:
            addr, priv = derive_sol_private(seed, u["sol_address_index"] or 0)
            lines.append(f"**{u['username']}** (idx {u['sol_address_index']})\nAddr: `{addr}`\nKey:  `{priv}`\n")
        try:
            await ctx.message.delete()
            dm = await ctx.author.create_dm()
            text = "".join(lines)
            for chunk in [text[i:i + 1900] for i in range(0, len(text), 1900)]:
                await dm.send(chunk)
            note = await ctx.channel.send(f"✅ <@{ctx.author.id}> SOL keys sent to DMs.")
            await asyncio.sleep(5)
            await note.delete()
        except:
            await ctx.reply("❌ Enable DMs to receive keys.")

def setup(bot):
    return GetSolKey(bot)
