import asyncio
import io
import discord
from db.helpers import get_top_by_balance, get_top_by_wagered
from bot.utils.image_leaderboard import generate_leaderboard_gif

INTERVAL = 300
_lb_msg_ids = {}

class LeaderboardMonitor:
    def __init__(self, bot):
        self.bot = bot

    async def start(self):
        await asyncio.sleep(20)
        print("✅ Leaderboard monitor running (5min interval)")
        while True:
            try:
                await self._update()
            except Exception as e:
                print(f"Leaderboard monitor error: {e}")
            await asyncio.sleep(INTERVAL)

    async def _update(self):
        top_bal = await get_top_by_balance(5)
        top_wag = await get_top_by_wagered(5)
        gif = await generate_leaderboard_gif(top_bal, top_wag)
        for guild in self.bot.guilds:
            try:
                ch = discord.utils.find(lambda c: hasattr(c, "name") and c.name == "leaderboard", guild.channels)
                if not ch:
                    continue
                old_id = _lb_msg_ids.get(guild.id)
                if old_id:
                    try:
                        await (await ch.fetch_message(old_id)).delete()
                    except:
                        pass
                else:
                    async for m in ch.history(limit=15):
                        if m.author == self.bot.user:
                            try:
                                await m.delete()
                            except:
                                pass
                sent = await ch.send(file=discord.File(io.BytesIO(gif), filename="leaderboard.gif"))
                _lb_msg_ids[guild.id] = sent.id
            except Exception as e:
                print(f"LB monitor guild error: {e}")
