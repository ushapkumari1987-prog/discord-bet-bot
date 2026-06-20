import discord
import os
import asyncio
from discord.ext import commands
from db.helpers import get_pool
from bot.utils.ltc_derive import wif_ltc
from bot.utils.embeds import error_embed

class GetLtcKey(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="getltckey", aliases=["ltckey"])
    async def getltckey(self, ctx):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        xpriv = os.environ.get("LTC_XPRIV")
        if not xpriv:
            await ctx.reply(embed=error_embed("`LTC_XPRIV` not set in .env"))
            return
        pool = await get_pool()
        async with pool.acquire() as conn:
            users = await conn.fetch("SELECT username,ltc_address,address_index FROM users WHERE ltc_address IS NOT NULL")
        if not users:
            await ctx.reply("No LTC addresses assigned yet.")
            return
        lines = ["**🔑 LTC Private Keys — DELETE AFTER USE**\n"]
        for u in users:
            addr, wif = wif_ltc(xpriv, u["address_index"] or 0)
            lines.append(f"**{u['username']}** (idx {u['address_index']})\nAddr: `{addr}`\nWIF:  `{wif}`\n")
        try:
            await ctx.message.delete()
            dm = await ctx.author.create_dm()
            text = "".join(lines)
            for chunk in [text[i:i + 1900] for i in range(0, len(text), 1900)]:
                await dm.send(chunk)
            note = await ctx.channel.send(f"✅ <@{ctx.author.id}> LTC keys sent to DMs.")
            await asyncio.sleep(5)
            await note.delete()
        except:
            await ctx.reply("❌ Enable DMs to receive keys.")

def setup(bot):
    return GetLtcKey(bot)
