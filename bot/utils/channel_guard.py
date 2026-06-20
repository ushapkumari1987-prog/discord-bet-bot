import discord
from bot.utils.embeds import error_embed

GAMBLE_CHANNELS = {"open-gamble", "gamble", "casino", "betting"}

async def require_gamble_channel(ctx) -> bool:
    ch = ctx.channel
    if hasattr(ch, "name") and ch.name in GAMBLE_CHANNELS:
        return True
    mention = discord.utils.find(
        lambda c: hasattr(c, "name") and c.name in GAMBLE_CHANNELS,
        ctx.guild.channels if ctx.guild else [])
    target = mention.mention if mention else "a **#open-gamble** channel"
    await ctx.reply(embed=error_embed(f"This command only works in {target}"))
    return False
