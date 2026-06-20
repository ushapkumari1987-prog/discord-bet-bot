import asyncio
import aiohttp

INTERVAL = 90

class SolDepositMonitor:
    def __init__(self, bot):
        self.bot = bot

    async def start(self):
        await asyncio.sleep(25)
        print("✅ SOL deposit monitor running (90s interval)")
        while True:
            try:
                await self._scan()
            except Exception as e:
                print(f"SOL monitor error: {e}")
            await asyncio.sleep(INTERVAL)

    async def _scan(self):
        from db.helpers import get_pool, credit_deposit
        RPC = "https://api.mainnet-beta.solana.com"
        pool = await get_pool()
        async with pool.acquire() as conn:
            users = await conn.fetch("SELECT discord_id,username,sol_address FROM users WHERE sol_address IS NOT NULL")
        if not users:
            return
        sol_price = await self._sol_price()
        async with aiohttp.ClientSession() as s:
            for u in users:
                try:
                    r = await s.post(RPC, json={"jsonrpc":"2.0","id":1,"method":"getSignaturesForAddress",
                        "params":[u["sol_address"],[{"limit":10}]]}, timeout=aiohttp.ClientTimeout(total=10))
                    sigs = (await r.json()).get("result", [])
                    for si in sigs:
                        sig = si.get("signature", "")
                        r2 = await s.post(RPC, json={"jsonrpc":"2.0","id":1,"method":"getTransaction",
                            "params":[sig,{"encoding":"json","commitment":"confirmed","maxSupportedTransactionVersion":0}]},
                            timeout=aiohttp.ClientTimeout(total=10))
                        tx = (await r2.json()).get("result")
                        if not tx or tx.get("meta", {}).get("err") is not None:
                            continue
                        keys = tx.get("transaction", {}).get("message", {}).get("accountKeys", [])
                        idx = next((i for i, k in enumerate(keys) if k == u["sol_address"]), None)
                        if idx is None:
                            continue
                        delta = tx["meta"]["postBalances"][idx] - tx["meta"]["preBalances"][idx]
                        if delta <= 0:
                            continue
                        async with pool.acquire() as c2:
                            exists = await c2.fetchrow("SELECT id FROM deposits WHERE tx_hash=$1", sig)
                            if exists:
                                continue
                            sol_amt = delta / 1e9
                            usd = round(sol_amt * sol_price, 2)
                            if usd < 0.50:
                                continue
                            await credit_deposit(u["discord_id"], usd)
                            await c2.execute(
                                "INSERT INTO deposits (discord_id,tx_hash,coin,amount,sol_amount,status,confirmed_at) VALUES ($1,$2,'sol',$3,$4,'confirmed',NOW())",
                                u["discord_id"], sig, str(usd), str(sol_amt))
                            print(f"💰 SOL deposit: {u['username']} +${usd:.2f}")
                            await self._notify(u["discord_id"], usd)
                        await asyncio.sleep(0.2)
                except Exception as e:
                    print(f"SOL scan error for {u['username']}: {e}")
                await asyncio.sleep(0.3)

    async def _sol_price(self):
        async with aiohttp.ClientSession() as s:
            try:
                r = await s.get("https://api.coingecko.com/api/v3/simple/price?ids=solana&vs_currencies=usd", timeout=aiohttp.ClientTimeout(total=8))
                return (await r.json()).get("solana", {}).get("usd", 150)
            except:
                return 150

    async def _notify(self, discord_id, usd):
        try:
            user = await self.bot.fetch_user(int(discord_id))
            await user.send(f"✅ **${usd:.2f}** SOL deposit confirmed!")
        except:
            pass
