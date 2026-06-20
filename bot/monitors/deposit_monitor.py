import asyncio
import aiohttp

INTERVAL = 60

class DepositMonitor:
    def __init__(self, bot):
        self.bot = bot

    async def start(self):
        await asyncio.sleep(15)
        print("✅ LTC deposit monitor running (60s interval)")
        while True:
            try:
                await self._scan()
            except Exception as e:
                print(f"LTC monitor error: {e}")
            await asyncio.sleep(INTERVAL)

    async def _scan(self):
        from db.helpers import get_pool, credit_deposit
        pool = await get_pool()
        async with pool.acquire() as conn:
            users = await conn.fetch("SELECT discord_id,username,ltc_address FROM users WHERE ltc_address IS NOT NULL")
        if not users:
            return
        ltc_price = await self._ltc_price()
        async with aiohttp.ClientSession() as s:
            for u in users:
                try:
                    r = await s.get(f"https://api.blockcypher.com/v1/ltc/main/addrs/{u['ltc_address']}/full?limit=5",
                        timeout=aiohttp.ClientTimeout(total=10))
                    d = await r.json()
                    for tx in d.get("txs", []):
                        if tx.get("confirmations", 0) < 1:
                            continue
                        th = tx.get("hash", "")
                        recv = sum(o.get("value", 0) for o in tx.get("outputs", []) if u["ltc_address"] in o.get("addresses", []))
                        if recv <= 0:
                            continue
                        async with pool.acquire() as conn2:
                            exists = await conn2.fetchrow("SELECT id FROM deposits WHERE tx_hash=$1", th)
                            if exists:
                                continue
                            ltc_amt = recv / 1e8
                            usd = round(ltc_amt * ltc_price, 2)
                            if usd < 0.50:
                                continue
                            await credit_deposit(u["discord_id"], usd)
                            await conn2.execute(
                                "INSERT INTO deposits (discord_id,tx_hash,coin,amount,ltc_amount,status,confirmed_at) VALUES ($1,$2,'ltc',$3,$4,'confirmed',NOW())",
                                u["discord_id"], th, str(usd), str(ltc_amt))
                            print(f"💰 LTC deposit: {u['username']} +${usd:.2f}")
                            await self._notify(u["discord_id"], usd, "LTC")
                except Exception as e:
                    print(f"LTC scan error for {u['username']}: {e}")
                await asyncio.sleep(0.5)

    async def _ltc_price(self):
        async with aiohttp.ClientSession() as s:
            try:
                r = await s.get("https://api.coingecko.com/api/v3/simple/price?ids=litecoin&vs_currencies=usd", timeout=aiohttp.ClientTimeout(total=8))
                return (await r.json()).get("litecoin", {}).get("usd", 80)
            except:
                return 80

    async def _notify(self, discord_id, usd, coin):
        try:
            user = await self.bot.fetch_user(int(discord_id))
            await user.send(f"✅ **${usd:.2f}** {coin} deposit confirmed and credited to your balance!")
        except:
            pass
