
import discord
from discord.ext import commands
import os
import importlib
import pkgutil
import asyncio


def _get_prefix(bot, message):
    owner_id = os.environ.get("OWNER_ID", "")
    if str(message.author.id) == owner_id:
        return [".", "$"]
    return ["$"]


async def create_bot():
    intents = discord.Intents.default()
    intents.message_content = True
    intents.members = True

    bot = commands.Bot(
        command_prefix=_get_prefix,
        intents=intents,
        help_command=None
    )

    @bot.event
    async def on_ready():
        print(f"\n✅ ZeTher Casino online as {bot.user} ({bot.user.id})")
        print(f"Servers: {len(bot.guilds)}")

        print("STEP 1")

        try:
            from db.helpers import get_pool
            print("STEP 2")

            await get_pool()
            print("STEP 3 - DB OK")

        except Exception as e:
            print(f"DB ERROR: {e}")

        try:
            print("STEP 4 - Loading cogs")
            await _load_cogs(bot)
            print("STEP 5 - Cogs loaded")

        except Exception as e:
            print(f"COG ERROR: {e}")

    @bot.event
    async def on_message(message):
        if message.author.bot:
            return

        print(f"MESSAGE: {message.content}")
        await bot.process_commands(message)

    @bot.event
    async def on_command_error(ctx, error):
        print(f"COMMAND ERROR: {error}")

    return bot


async def _load_cogs(bot):
    import bot.commands as cmd_pkg
    import bot.commands.games as games_pkg
    import bot.commands.owner as owner_pkg

    loaded = 0

    for pkg in [cmd_pkg, games_pkg, owner_pkg]:
        print(f"Scanning {pkg.__name__}")

        for _, name, _ in pkgutil.iter_modules(pkg.__path__):
            module_path = f"{pkg.__name__}.{name}"

            try:
                print(f"Loading {module_path}")

                mod = importlib.import_module(module_path)

                if hasattr(mod, "setup"):
                    await bot.add_cog(mod.setup(bot))
                    loaded += 1

            except Exception as e:
                print(f"Failed to load {module_path}: {e}")

    print(f"Loaded {loaded} command cogs")
