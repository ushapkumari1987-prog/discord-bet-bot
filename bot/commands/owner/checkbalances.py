import discord
import os
import aiohttp
import asyncio
from discord.ext import commands
from db.helpers import get_pool, credit_deposit
from bot.utils.embeds import BRAND_COLOR, FOOTER

class CheckBalances(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="checkbalances", aliases=["checkbal", "scan"])
    async def checkbalances(self, ctx):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        scanning = await ctx.reply("🔍 Scanning deposit addresses for missed credits...")
        pool = await get_pool()
        async with pool.acquire() as conn:
            users = await conn.fetch("SELECT discord_id,username,ltc_address,sol_address FROM users WHERE ltc_address IS NOT NULL OR sol_address IS NOT NULL")
        credited = 0
        async with aiohttp.ClientSession() as s:
            try:
                rp = await s.get("https://api.coingecko.com/api/v3/simple/price?ids=litecoin,solana&vs_currencies=usd", timeout=aiohttp.ClientTimeout(total=8))
                pd = await rp.json()
                ltc_p = pd.get("litecoin", {}).get("usd", 80)
                sol_p = pd.get("solana", {}).get("usd", 150)
            except:
                ltc_p = 80
                sol_p = 150
            for u in users:
                if u["ltc_address"]:
                    try:
                        r = await s.get(f"https://api.blockcypher.com/v1/ltc/main/addrs/{u['ltc_address']}/full?limit=10", timeout=aiohttp.ClientTimeout(total=10))
                        d = await r.json()
                        async with pool.acquire() as conn2:
                            for tx in d.get("txs", []):
                                if tx.get("confirmations", 0) < 1:
                                    continue
                                th = tx.get("hash", "")
                                recv = sum(o.get("value", 0) for o in tx.get("outputs", []) if u["ltc_address"] in o.get("addresses", []))
                                if recv <= 0:
                                    continue
                                exists = await conn2.fetchrow("SELECT id FROM deposits WHERE tx_hash=$1", th)
                                if exists:
                                    continue
                                ltc_amt = recv / 1e8
                                usd = round(ltc_amt * ltc_p, 2)
                                if usd < 0.50:
                                    continue
                                await credit_deposit(u["discord_id"], usd)
                                await conn2.execute("INSERT INTO deposits (discord_id,tx_hash,coin,amount,ltc_amount,status,confirmed_at) VALUES ($1,$2,'ltc',$3,$4,'confirmed',NOW())",
                                    u["discord_id"], th, str(usd), str(ltc_amt))
                                credited += 1
                                print(f"Credited missed: {u['username']} ${usd:.2f} LTC")
                    except:
                        pass
                    await asyncio.sleep(0.5)
        await scanning.delete()
        e = discord.Embed(color=BRAND_COLOR, title="🔍 Scan Complete")
        e.description = f"Scanned {len(users)} users. Credited **{credited}** missed deposits."
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return CheckBalances(bot)
