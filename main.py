import asyncio
import os
from dotenv import load_dotenv
load_dotenv()

from bot.bot import create_bot

async def main():
    bot = await create_bot()
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise ValueError("DISCORD_TOKEN not set in .env")
    await bot.start(token)

if __name__ == "__main__":
    asyncio.run(main())
