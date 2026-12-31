"""`.setup` channel creation, activity logs, big/lucky win feeds and withdrawal decline reasons."""
import asyncio
from decimal import Decimal

import discord
from PIL import Image, ImageDraw

import rowager_pvp as pvp

BIG_WIN_PROFIT = Decimal("5")   # public feed: profit above $5
LUCKY_MULTI = Decimal("10")     # public feed: multiplier above 10x
SPACE = "\u2800"                # blank character Discord does not turn into "-"
G = {}

# key: (icon, title)
PUBLIC = {
    "announce": ("📢", "Announcements"), "general": ("💬", "General"), "giveaway": ("🎁", "Giveaway"),
    "games": ("🎮", "Games"), "rain": ("🌧️", "Rain"), "bigwin": ("💰", "Big Wins"), "lucky": ("🍀", "Lucky Wins"),
}
PRIVATE = {
    "deposit": ("📥", "Deposit Logs"), "withdraw": ("📤", "Withdraw Tries"), "decision": ("⚖️", "Withdraw Results"),
    "tip": ("💸", "Tip Logs"), "bet": ("🎲", "Bet Logs"), "pvp": ("⚔️", "PvP Logs"), "rainlog": ("☔", "Rain Logs"),
    "reward": ("🏅", "Reward Logs"), "admin": ("🛡️", "Admin Logs"), "other": ("🧾", "Other Money"),
    "command": ("⌨️", "Command Logs"), "error": ("⚠️", "Error Logs"), "member": ("👥", "Member Logs"),
    "message": ("✏️", "Message Logs"),
}
READ_ONLY = {"announce", "rain", "bigwin", "lucky"}


def channel_name(key):
    icon, title = {**PUBLIC, **PRIVATE}[key]
    bold = "".join(
        chr(0x1D5D4 + ord(c) - 65) if "A" <= c <= "Z" else
        chr(0x1D5EE + ord(c) - 97) if "a" <= c <= "z" else
        SPACE if c == " " else c for c in title)
    return f"「{icon}」{bold}"


def db():
    return G["bot"].db


async def send(key, text):
    try:
        channel_id = int(await db().setting(f"logch:{key}", "0") or 0)
        channel = G["bot"].get_channel(channel_id) if channel_id else None
        if channel:
            view = discord.ui.LayoutView()
            view.add_item(discord.ui.Container(discord.ui.TextDisplay(text[:3800]),
                                               accent_colour=discord.Colour(0x0642FF)))
            await channel.send(view=view, allowed_mentions=discord.AllowedMentions.none())
    except Exception as exc:
        print(f"[LOGS] {key}: {type(exc).__name__}: {exc}")


def win_card(title, name, avatar, game, bet, payout):
    img = Image.new("RGB", (1200, 520), (9, 16, 38))
    d = ImageDraw.Draw(img)
    white, muted, lime = (245, 247, 255), (140, 165, 225), (215, 243, 107)
    d.text((60, 62), "Rowager", font=pvp.font(40), fill=white, anchor="lm")
    d.text((1140, 62), title, font=pvp.font(32), fill=lime, anchor="rm")
    d.line((60, 110, 1140, 110), fill=(52, 72, 130), width=2)
    d.rounded_rectangle((60, 140, 1140, 470), 30, fill=(20, 34, 72))
    pvp.circle_avatar(img, avatar, 100, 180, 110)
    d.text((240, 215), name[:20], font=pvp.font(44), fill=white, anchor="lm")
    d.text((240, 270), game, font=pvp.font(30, False), fill=muted, anchor="lm")
    d.text((1100, 235), f"{payout / bet:.2f}x", font=pvp.font(76), fill=lime, anchor="rm")
    for x, label, value, colour in ((100, "BET", bet, white), (640, "PAYOUT", payout, lime)):
        d.text((x, 355), label, font=pvp.font(22), fill=muted, anchor="lm")
        d.text((x, 415), money(value), font=pvp.font(56), fill=colour, anchor="lm")
    return pvp.png(img, "win.png")


async def post_win(key, title, user_id, game, bet, payout):
    try:
        bot = G["bot"]
        channel = bot.get_channel(int(await db().setting(f"logch:{key}", "0") or 0))
        if not channel:
            return
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)
        avatar = await G["_mr_avatar_bytes"](user)
        await channel.send(file=win_card(title, pvp.clean_name(user), avatar, game, bet, payout))
    except Exception as exc:
        print(f"[LOGS] {key} card: {type(exc).__name__}: {exc}")


def route(kind):
    if kind in ("deposit", "manual_deposit"):
        return "deposit"
    if kind.startswith("tip"):
        return "tip"
    if kind.startswith(("pvp", "sos")):
        return "pvp"
    if "rain" in kind:
        return "rainlog"
    if kind.startswith("admin") or kind in ("adjustment", "credit"):
        return "admin"
    if kind.startswith("withdraw") or kind == "manual_withdraw":
        return "decision"
    if any(w in kind for w in ("reward", "claim", "rakeback", "daily", "bonus", "code")):
        return "reward"
    return "other"


def money(value):
    return G["money"](value)


async def on_ledger(row):
    kind, amount, uid = row["kind"], Decimal(str(row["amount"])), row["user_id"]
    if kind in ("tip", "tip_sent", "tip_received"):
        if amount >= 0:
            return  # the sender's entry already names both people
        other = "".join(c for c in row["note"] if c.isdigit())
        await send("tip", f"**Tip** <@{uid}> → <@{other}>: **{money(-amount)}**")
    else:
        await send(route(kind), f"**{kind}** <@{uid}> (`{uid}`): **{money(amount)}**\n"
                                f"Balance after: {money(row['balance_after'] or 0)}\n{row['note'][:300]}")
    if kind in ("pvp_win", "sos_win"):
        profit = amount - amount / Decimal("1.98") if kind == "pvp_win" else amount
        if profit > BIG_WIN_PROFIT:
            stake = amount / Decimal("1.98") if kind == "pvp_win" else amount
            await post_win("bigwin", "BIG WIN", uid, "PvP", stake, amount)


async def on_game(row):
    bet, payout = Decimal(str(row["bet"])), Decimal(str(row["payout"]))
    multi = payout / bet if bet > 0 else Decimal("0")
    line = f"<@{row['user_id']}> · **{row['game']}** · bet {money(bet)} · payout {money(payout)} · {multi:.2f}x"
    await send("bet", line)
    if payout - bet > BIG_WIN_PROFIT:
        await post_win("bigwin", "BIG WIN", row["user_id"], str(row["game"]).title(), bet, payout)
    if multi > LUCKY_MULTI:
        await post_win("lucky", "LUCKY WIN", row["user_id"], str(row["game"]).title(), bet, payout)


async def watch(table, handler):
    """Post each new row once. The position survives restarts."""
    key = f"logpos:{table}"
    position = int(await db().setting(key, "-1"))
    if position < 0:
        position = await db().pool.fetchval(f"SELECT COALESCE(MAX(id),0) FROM {table}")
        await db().set_setting(key, str(position))
    while True:
        try:
            rows = await db().pool.fetch(
                f"SELECT * FROM {table} WHERE id>$1 AND created_at < NOW() - INTERVAL '3 seconds' "
                f"ORDER BY id LIMIT 20", position)
            for row in rows:
                await handler(row)
                position = row["id"]
                await db().set_setting(key, str(position))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[LOGS] {table}: {type(exc).__name__}: {exc}")
        await asyncio.sleep(3)


async def create_channels(interaction):
    guild, ctx = interaction.guild, interaction._ctx
    if not guild.me.guild_permissions.manage_channels:
        return await ctx.send("Give me the Manage Channels permission first.")
    hidden = {guild.default_role: discord.PermissionOverwrite(view_channel=False),
              guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
              interaction.user: discord.PermissionOverwrite(view_channel=True)}
    read_only = {guild.default_role: discord.PermissionOverwrite(send_messages=False),
                 guild.me: discord.PermissionOverwrite(send_messages=True)}
    made = 0
    for label, keys, rights in (("✦ ROWAGER", PUBLIC, {}), ("✦ STAFF LOGS", PRIVATE, hidden)):
        category = discord.utils.get(guild.categories, name=label)
        if category is None:
            category = await guild.create_category(label, overwrites=rights)
        for key in keys:
            saved = int(await db().setting(f"logch:{key}", "0") or 0)
            if guild.get_channel(saved):
                continue
            channel = discord.utils.get(category.text_channels, name=channel_name(key))
            if channel is None:
                overwrites = hidden if keys is PRIVATE else read_only if key in READ_ONLY else {}
                channel = await guild.create_text_channel(channel_name(key), category=category,
                                                          overwrites=overwrites)
                made += 1
            await db().set_setting(f"logch:{key}", str(channel.id))
    rain = int(await db().setting("logch:rain", "0"))
    G["bot"].rain_log_channel_id = rain
    await db().set_setting("rainlog_channel_id", str(rain))
    await ctx.send(f"Setup done. Created {made} channel(s). Rains will post in <#{rain}>.")


def setup(g):
    G.update(g)
    bot, prefix_command = g["bot"], g["prefix_command"]
    old_setup = g["betify_setup_command"].__prefix_original__
    bot.remove_command("setup")

    @prefix_command(name="setup")
    async def setup_command(interaction, feature: str = "all"):
        if feature.lower() in ("all", "server"):
            return await G["build_server"](interaction)
        if feature.lower() in ("ticket", "channel"):
            return await old_setup(interaction, feature)
        owners = set(G.get("EXTRA_OWNER_IDS", ())) | {int(G["config"].OWNER_ID)}
        if interaction.guild is None or interaction.user.id not in owners:
            return await interaction._ctx.send("Only a bot owner can run this, inside a server.")
        await create_channels(interaction)

    # ---- every withdrawal attempt, including refused ones
    finish = g["_finish_withdrawal_request"]

    async def logged_finish(user, amount_text, crypto, address, source_ctx=None):
        count = "SELECT COUNT(*) FROM withdrawals WHERE user_id=$1"
        before = await db().pool.fetchval(count, user.id)
        head = f"<@{user.id}> (`{user.id}`) · `{amount_text}` {crypto}\nAddress: `{str(address)[:120]}`"
        try:
            return await finish(user, amount_text, crypto, address, source_ctx)
        finally:
            made = await db().pool.fetchval(count, user.id) > before
            left = await G["_tip_lock_left"](user.id)
            status = "submitted" if made else (
                f"refused, {money(left)} wagering left" if left > 0 else "refused")
            await send("withdraw", f"**Withdraw try: {status}**\n{head}")

    g["_finish_withdrawal_request"] = logged_finish

    # ---- decline asks for a written reason
    view_class = g["WithdrawalAdminView"]
    original_decline = view_class.decline

    class Reason(discord.ui.Modal, title="Decline withdrawal"):
        reason = discord.ui.TextInput(label="Reason", style=discord.TextStyle.paragraph, max_length=500)

        def __init__(self, view):
            super().__init__()
            self.view = view

        async def on_submit(self, interaction):
            row = await self.view._get_row()
            if not row or str(row["status"]).lower() != "pending":
                return await interaction.response.send_message("Already processed.", ephemeral=True)
            await original_decline(self.view, interaction)
            row = await self.view._get_row()
            if str(row["status"]).lower() != "declined":
                return
            text = str(self.reason)
            await send("decision", f"**Withdrawal #{row['id']} declined** by <@{interaction.user.id}>\n"
                                   f"User: <@{row['user_id']}> · {money(row['amount'])}\nReason: {text}")
            try:
                user = bot.get_user(row["user_id"]) or await bot.fetch_user(row["user_id"])
                await user.send(f"Withdrawal #{row['id']} was declined.\nReason: {text}",
                                allowed_mentions=discord.AllowedMentions.none())
            except discord.HTTPException:
                await interaction.followup.send("Declined, but I could not DM the user.", ephemeral=True)

    async def decline(self, interaction):
        if await self._admin_check(interaction):
            await interaction.response.send_modal(Reason(self))

    view_class.decline = decline

    original_accept = view_class.accept

    async def accept(self, interaction):
        before = await self._get_row()
        await original_accept(self, interaction)
        row = await self._get_row()
        if row and before["status"] == "pending" and row["status"] == "approved":
            await send("decision", f"**Withdrawal #{row['id']} approved** by <@{interaction.user.id}>\n"
                                   f"User: <@{row['user_id']}> · {money(row['amount'])} {row['currency']}")

    view_class.accept = accept

    # ---- commands, errors, members, messages
    async def on_command(ctx):
        await send("command", f"<@{ctx.author.id}> in <#{ctx.channel.id}>: `{ctx.message.content[:300]}`")

    async def on_command_error(ctx, error):
        if type(error).__name__ != "CommandNotFound":
            await send("error", f"<@{ctx.author.id}> `{ctx.message.content[:200]}`\n{str(error)[:500]}")

    async def on_member_join(member):
        await send("member", f"➕ <@{member.id}> joined. Account made <t:{int(member.created_at.timestamp())}:R>.")

    async def on_member_remove(member):
        await send("member", f"➖ <@{member.id}> (`{member.name}`) left.")

    async def on_message_delete(message):
        if message.guild and not message.author.bot:
            await send("message", f"🗑️ <@{message.author.id}> in <#{message.channel.id}>\n{message.content[:1500]}")

    async def on_message_edit(before, after):
        if after.guild and not after.author.bot and before.content != after.content:
            await send("message", f"✏️ <@{after.author.id}> in <#{after.channel.id}>\n"
                                  f"Before: {before.content[:800]}\nAfter: {after.content[:800]}")

    for listener in (on_command, on_command_error, on_member_join, on_member_remove,
                     on_message_delete, on_message_edit):
        bot.add_listener(listener, listener.__name__)

    tasks = []

    async def on_ready():
        if tasks:
            return
        tasks.append(None)
        while getattr(bot.db, "pool", None) is None:
            await asyncio.sleep(1)
        rain = int(await bot.db.setting("logch:rain", "0") or 0)
        if rain:  # startup resets the rain channel, so restore the one .setup made
            bot.rain_log_channel_id = rain
        tasks.append(asyncio.create_task(watch("transactions", on_ledger)))
        tasks.append(asyncio.create_task(watch("game_history", on_game)))

    bot.add_listener(on_ready, "on_ready")
