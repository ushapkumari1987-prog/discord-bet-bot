import discord
import os
import aiohttp
import asyncio
from discord.ext import commands
from db.helpers import get_pool, get_house
from bot.utils.embeds import BRAND_COLOR, FOOTER

async def _price(coin):
    async with aiohttp.ClientSession() as s:
        try:
            r = await s.get(f"https://api.coingecko.com/api/v3/simple/price?ids={coin}&vs_currencies=usd", timeout=aiohttp.ClientTimeout(total=8))
            d = await r.json()
            return d.get(coin, {}).get("usd", 80 if coin == "litecoin" else 150)
        except:
            return 80 if coin == "litecoin" else 150

async def _ltc_bal(addr):
    async with aiohttp.ClientSession() as s:
        try:
            r = await s.get(f"https://api.blockcypher.com/v1/ltc/main/addrs/{addr}/balance", timeout=aiohttp.ClientTimeout(total=10))
            d = await r.json()
            return (d.get("balance", 0) + d.get("unconfirmed_balance", 0)) / 1e8
        except:
            return 0

async def _sol_bal(addr):
    async with aiohttp.ClientSession() as s:
        try:
            r = await s.post("https://api.mainnet-beta.solana.com",
                json={"jsonrpc": "2.0", "id": 1, "method": "getBalance", "params": [addr, {"commitment": "confirmed"}]},
                timeout=aiohttp.ClientTimeout(total=10))
            d = await r.json()
            return (d.get("result", {}).get("value", 0)) / 1e9
        except:
            return 0

class OwnerBal(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="ownerbal", aliases=["mybal", "ownerbalance"])
    async def ownerbal(self, ctx):
        if str(ctx.author.id) != os.environ.get("OWNER_ID", ""):
            return
        scanning = await ctx.reply(embed=discord.Embed(color=0x7C3AED, description="🔍 Scanning all deposit addresses on-chain..."))
        pool = await get_pool()
        async with pool.acquire() as conn:
            users = await conn.fetch(
                "SELECT username,ltc_address,sol_address FROM users WHERE ltc_address IS NOT NULL OR sol_address IS NOT NULL")
        ltc_price, sol_price, house = await asyncio.gather(_price("litecoin"), _price("solana"), get_house())
        total_ltc = 0.0
        ltc_lines = []
        total_sol = 0.0
        sol_lines = []
        for u in users:
            if u["ltc_address"]:
                b = await _ltc_bal(u["ltc_address"])
                if b > 0:
                    total_ltc += b
                    ltc_lines.append(f"`{u['ltc_address']}` ({u['username']}) — {b:.8f} LTC")
                await asyncio.sleep(0.3)
            if u["sol_address"]:
                b = await _sol_bal(u["sol_address"])
                if b > 0:
                    total_sol += b
                    sol_lines.append(f"`{u['sol_address']}` ({u['username']}) — {b:.6f} SOL")
                await asyncio.sleep(0.2)
        owner_addr = os.environ.get("LTC_ADDRESS", "")
        owner_ltc = await _ltc_bal(owner_addr) if owner_addr else 0.0
        grand = (total_ltc + owner_ltc) * ltc_price + total_sol * sol_price

        def _trunc(lines):
            out = lines[:8]
            if len(lines) > 8:
                out.append(f"…+{len(lines) - 8} more")
            return "\n".join(out) if out else "All empty"

        e = discord.Embed(color=BRAND_COLOR, title="💼 Real On-Chain Balances").set_footer(text="ZeTher Casino • Sent via DM").set_timestamp()
        e.add_field(name=f"🔵 LTC Deposit Wallets ({len([u for u in users if u['ltc_address']])})",
            value=f"{_trunc(ltc_lines)}\n\n**Total: {total_ltc:.8f} LTC ≈ ${total_ltc * ltc_price:.2f}**", inline=False)
        if owner_addr:
            e.add_field(name="🔵 Main LTC Address", value=f"`{owner_addr}`\n**{owner_ltc:.8f} LTC ≈ ${owner_ltc * ltc_price:.2f}**", inline=False)
        if any(u["sol_address"] for u in users):
            e.add_field(name=f"🟣 SOL Deposit Wallets ({len([u for u in users if u['sol_address']])})",
                value=f"{_trunc(sol_lines)}\n\n**Total: {total_sol:.6f} SOL ≈ ${total_sol * sol_price:.2f}**", inline=False)
        e.add_field(name="💰 Grand Total", value=f"**≈ ${grand:.2f} USD**", inline=True)
        e.add_field(name="🏰 House (DB)", value=f"**${float(house['balance']):.2f}**", inline=True)

        await scanning.delete()
        try:
            await ctx.message.delete()
            dm = await ctx.author.create_dm()
            await dm.send(embed=e)
            note = await ctx.channel.send(embed=discord.Embed(color=BRAND_COLOR, description=f"✅ <@{ctx.author.id}> Sent to DMs.").set_footer(text=FOOTER))
            await asyncio.sleep(5)
            await note.delete()
        except:
            await ctx.channel.send(embed=e)

def setup(bot):
    return OwnerBal(bot)
