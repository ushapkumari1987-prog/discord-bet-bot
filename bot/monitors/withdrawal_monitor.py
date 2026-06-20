import asyncio

class WithdrawalMonitor:
    def __init__(self, bot):
        self.bot = bot

    async def start(self):
        await asyncio.sleep(30)
        print("✅ Withdrawal monitor running (10min interval)")
        while True:
            try:
                await self._check()
            except Exception as e:
                print(f"Withdrawal monitor error: {e}")
            await asyncio.sleep(600)

    async def _check(self):
        from db.helpers import get_pool
        pool = await get_pool()
        async with pool.acquire() as conn:
            pending = await conn.fetch(
                "SELECT * FROM withdrawals WHERE status='pending' AND created_at < NOW() - INTERVAL '10 minutes'")
        if pending:
            print(f"⚠️ {len(pending)} pending withdrawals:")
            for w in pending:
                print(f"  {w['username']} ${float(w['usd_amount']):.2f} {w['coin']} → {w['address']}")
            try:
                import os
                owner_id = os.environ.get("OWNER_ID", "")
                if owner_id:
                    owner = await self.bot.fetch_user(int(owner_id))
                    lines = [f"• {w['username']} ${float(w['usd_amount']):.2f} {w['coin']}" for w in pending]
                    await owner.send(f"⚠️ **{len(pending)} pending withdrawal(s):**\n" + "\n".join(lines))
            except:
                pass
