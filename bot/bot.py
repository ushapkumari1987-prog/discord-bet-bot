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
        print(f"   Servers: {len(bot.guilds)}")

        from db.helpers import get_pool

        try:
            await get_pool()
            print("✅ DB connected and tables ready")
        except Exception as e:
            print(f"❌ DB ERROR: {e}")

        try:
            await _load_cogs(bot)
            print("✅ Cogs loaded")
        except Exception as e:
            print(f"❌ COG ERROR: {e}")

        try:
            from bot.monitors.deposit_monitor import DepositMonitor
            from bot.monitors.sol_deposit_monitor import SolDepositMonitor
            from bot.monitors.withdrawal_monitor import WithdrawalMonitor
            from bot.monitors.leaderboard_monitor import LeaderboardMonitor

            asyncio.create_task(DepositMonitor(bot).start())
            asyncio.create_task(SolDepositMonitor(bot).start())
            asyncio.create_task(WithdrawalMonitor(bot).start())
            asyncio.create_task(LeaderboardMonitor(bot).start())

            print("✅ Monitors started")

        except Exception as e:
            print(f"❌ MONITOR ERROR: {e}")

    @bot.event
    async def on_message(message):
        if message.author.bot:
            return

        print(f"MESSAGE: {message.content}")
        await bot.process_commands(message)

    @bot.event
    async def on_command_error(ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return

        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.reply(
                f"❌ Missing argument: `{error.param.name}`"
            )
            return

        print(f"Error in {ctx.command}: {error}")

    return bot


async def _load_cogs(bot):
    import bot.commands as cmd_pkg
    import bot.commands.games as games_pkg
    import bot.commands.owner as owner_pkg

    loaded = 0

    for pkg in [cmd_pkg, games_pkg, owner_pkg]:
        for _, name, _ in pkgutil.iter_modules(pkg.__path__):
            module_path = f"{pkg.__name__}.{name}"

            try:
                mod = importlib.import_module(module_path)

                if hasattr(mod, "setup"):
                    await bot.add_cog(mod.setup(bot))
                    loaded += 1
                    print(f"   Loaded: {name}")

            except Exception as e:
                print(f"   Failed to load {name}: {e}")

    print(f"   Loaded {loaded} command cogs")
