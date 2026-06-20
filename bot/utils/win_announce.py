import discord

async def announce_result(guild, username, game, bet, payout, won):
    if not guild or not won or payout < 0.5:
        return
    ch = discord.utils.find(lambda c: hasattr(c, "name") and c.name == "win-announce", guild.channels)
    if not ch:
        return
    embed = discord.Embed(color=0x00E676,
        description=f"🎉 **{username}** won **${payout:.2f}** on **{game.upper()}**! (bet: ${bet:.2f})")
    try:
        await ch.send(embed=embed)
    except Exception:
        pass
