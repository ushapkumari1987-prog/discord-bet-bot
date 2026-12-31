"""`.setup server`: member-gated channels, Terms of Service gate, panels, logs; owner exemptions."""
import asyncio
import json

import discord

import rowager_logs as logs
import rowager_pvp as pvp

MEMBER_ROLE_ID = 1588075646104510595
NEW_OWNER_ID = 901847988589191178
G = {}

# Channels you chose yourself. These always win over the ones .setup makes.
FIXED = {"sos": 1588098153637486645, "transactions": 1588098145773027328, "depolog": 1588098145773027328,
         "rain": 1588098138248319026, "wager-leaderboard": 1588103424010879069,
         "latest-bets": 1588098144145510491}
FIXED_LOGS = {"rain": FIXED["rain"], "deposit": FIXED["depolog"], "withdraw": FIXED["depolog"],
              "decision": FIXED["depolog"]}

# key: (icon, title, kind)   kind: read | chat | panel | tos | staff
LAYOUT = {
    "✦ START": {"tos": ("📜", "Terms", "tos")},
    "✦ INFO": {"announce": ("📢", "Announcements", "read"), "giveaway": ("🎁", "Giveaway", "read"),
               "tickets": ("🎫", "Tickets", "read"), "game-help": ("❓", "Game Help", "read"),
               "wager-leaderboard": ("🏆", "Leaderboard", "read"), "house-balance": ("🏦", "House Balance", "read"),
               "vip": ("⭐", "VIP", "read")},
    "✦ PANELS": {"p-deposit": ("📥", "Deposit", "panel"), "p-withdraw": ("📤", "Withdraw", "panel"),
                 "p-balance": ("👛", "Balance", "panel"), "p-rewards": ("🎀", "Rewards", "panel"),
                 "p-games": ("🎮", "Games", "panel"), "p-affiliate": ("🤝", "Affiliate", "panel")},
    "✦ REWARDS": {"daily": ("📅", "Daily", "read"), "promos": ("🎟️", "Promos", "read"),
                  "rain": ("🌧️", "Rain", "read")},
    "✦ WINS": {"bigwin": ("💰", "Big Wins", "read"), "lucky": ("🍀", "Lucky Wins", "read"),
               "latest-bets": ("🎲", "Latest Bets", "read"), "transactions": ("🧾", "Withdrawals", "read")},
    "✦ CHAT": {"general": ("💬", "General", "chat"), "vouches": ("✅", "Vouches", "read")},
    "✦ PLAY": {"find-opponent": ("⚔️", "Find Opponent", "chat"), "sos": ("🤝", "Split Or Steal", "read"),
               "play-1": ("🕹️", "Play One", "chat"), "play-2": ("🕹️", "Play Two", "chat"),
               "play-3": ("🕹️", "Play Three", "chat")},
    "✦ STAFF LOGS": {**{k: (i, t, "staff") for k, (i, t) in logs.PRIVATE.items()},
                     "depolog": ("🔔", "Deposit Alerts", "staff"),
                     "withdraw-requests": ("📝", "Withdraw Requests", "staff")},
}
LOG_KEYS = {"announce", "general", "giveaway", "rain", "bigwin", "lucky", *logs.PRIVATE}

# key: (title, text, ((button label, command), ...))
PANELS = {
    "p-deposit": ("Deposit", "Get your deposit address. Check the coin and network before sending.",
                  (("Deposit", "deposit"),)),
    "p-withdraw": ("Withdraw", "$1 minimum. Complete your wagering requirement first.",
                   (("Withdraw", "withdraw"),)),
    "p-balance": ("Balance", "See your balance. Only you can see the reply.",
                  (("Balance", "balance"), ("History", "history"))),
    "p-rewards": ("Rewards", "Claim your rewards.", (("Daily", "daily"), ("Rakeback", "rakeback"))),
    "p-games": ("Games", "House games and PvP. Play in the play channels.", (("Games", "games"), ("PvP", "pvp"))),
    "p-affiliate": ("Affiliate", "Your referral code and earnings.", (("Affiliate", "affiliate"),)),
}

TERMS = """## Terms of Service
**Eligibility and risk**
You must meet the legal gambling age and be allowed to participate where you live. Use your own account and authorized funds. Wagers can lose their full value. Winnings are never guaranteed.
**Deposits and withdrawals**
Use the correct crypto, network and address. Blockchain transfers are irreversible. Deposit, withdrawal and network fees may apply. Withdrawals require sufficient withdrawable funds and applicable fees. Network processing can take time.
**Wagering**
Deposits, rains, rewards and tips need 1x wagering; streamer tips need 5x. Settled house-game bets count, except Limbo and Upgrader bets below 1.5x. PvP, transfers, vault moves and cancelled or duplicate bets do not count. PvP, tipping and hosting are locked until wagering is complete.
**Games and PvP**
Human PvP has a 1% pot fee; equal-stake 1v1 wins pay 1.98x. Draws and ties are refunded. PvP does not count toward wagered statistics, rewards or races.
**Rewards**
Rewards are subject to their displayed eligibility, claim times and wagering terms. Reward rates, offers and eligibility may change.
**Fair play**
No cheating, bug exploitation, collusion, self-referrals, fraud or bypassing limits. Report bugs to staff. Accounts may be restricted and illegitimate rewards or winnings reversed after review.
**Community rules**
No begging for free money, rains, promos or giveaways. Unsolicited advertising is not allowed. Follow each channel's purpose.
Reply with .report to report begging. Deliberately false reports can receive warnings; good-faith reports are not punished. Bans require manual owner review.
**Accounts and support**
Keep your account secure. You are responsible for your activity and receiving addresses. Contact staff about errors or disputes. Affected activity may be paused during review.
**Agreement**
By accepting, you agree to these terms and the displayed game conditions. Terms may be updated for future use. Existing acceptance remains valid; updates do not require you to accept again."""

join_messages = {}


def owners():
    return {int(G["config"].OWNER_ID), NEW_OWNER_ID}


def box(*items):
    view = discord.ui.LayoutView(timeout=None)
    view.add_item(discord.ui.Container(*items, accent_colour=discord.Colour(0x0642FF)))
    return view


def tos_view(mention=""):
    button = discord.ui.Button(label="Accept", style=discord.ButtonStyle.success, custom_id="rowager_tos_accept")

    async def accept(interaction):
        role = interaction.guild.get_role(MEMBER_ROLE_ID)
        if role is None:
            return await interaction.response.send_message("The member role is missing. Tell staff.", ephemeral=True)
        try:
            await interaction.user.add_roles(role, reason="Accepted Terms of Service")
        except discord.Forbidden:
            return await interaction.response.send_message("I can't give you the role. Tell staff.", ephemeral=True)
        await interaction.response.send_message("Accepted. Welcome!", ephemeral=True)
        await logs.send("member", f"✅ <@{interaction.user.id}> accepted the Terms of Service.")
        old = join_messages.pop(interaction.user.id, None)
        if old:
            try:
                await old.delete()
            except discord.HTTPException:
                pass

    button.callback = accept
    items = [discord.ui.TextDisplay(mention)] if mention else []
    return box(*items, discord.ui.TextDisplay(TERMS[:3900 - len(mention)]), discord.ui.ActionRow(button))


class Private:
    """A button interaction whose replies only the clicker can see."""

    def __init__(self, interaction):
        self._real = interaction
        real_response, real_followup = interaction.response, interaction.followup

        class Response:
            def __getattr__(self, name):
                return getattr(real_response, name)

            async def send_message(self, *args, **kwargs):
                kwargs["ephemeral"] = True
                return await real_response.send_message(*args, **kwargs)

            async def defer(self, *args, **kwargs):
                kwargs["ephemeral"] = True
                return await real_response.defer(*args, **kwargs)

        class Followup:
            def __getattr__(self, name):
                return getattr(real_followup, name)

            async def send(self, *args, **kwargs):
                kwargs["ephemeral"] = True
                return await real_followup.send(*args, **kwargs)

        self.response, self.followup = Response(), Followup()

    def __getattr__(self, name):
        return getattr(self._real, name)


def panel_view(key):
    title, text, actions = PANELS[key]
    buttons = []
    for label, name in actions:
        button = discord.ui.Button(label=label, style=discord.ButtonStyle.primary,
                                   custom_id=f"rowager_panel:{key}:{name}")

        async def press(interaction, name=name):
            try:
                if name == "pvp":
                    await interaction.response.send_message(file=pvp.pvp_image(), ephemeral=True)
                else:
                    command = G["bot"].get_command(name)
                    await command.callback.__prefix_original__(Private(interaction))
            except Exception as exc:
                print(f"[PANEL] {name}: {type(exc).__name__}: {exc}")
                send = interaction.followup.send if interaction.response.is_done() else interaction.response.send_message
                await send(f"Type `.{name}` in a play channel to use this.", ephemeral=True)

        button.callback = press
        buttons.append(button)
    return box(discord.ui.TextDisplay(f"## {title}\n{text}"), discord.ui.ActionRow(*buttons))


def rules(guild, member_role, kind):
    O = discord.PermissionOverwrite
    mine = O(view_channel=True, send_messages=True, manage_messages=True, attach_files=True, embed_links=True)
    result = {guild.me: mine, guild.default_role: O(view_channel=False)}
    if kind == "tos":
        result[guild.default_role] = O(view_channel=True, send_messages=False, read_message_history=True)
        result[member_role] = O(view_channel=False)
    elif kind == "staff":
        result[member_role] = O(view_channel=False)
        for uid in owners():
            member = guild.get_member(uid)
            if member:
                result[member] = O(view_channel=True)
    else:
        result[member_role] = O(view_channel=True, read_message_history=True, send_messages=kind == "chat")
    return result


async def apply_saved():
    """Startup points features back at old channel IDs, so re-apply the ones from .setup."""
    bot = G["bot"]
    for key, channel_id in FIXED_LOGS.items():
        await bot.db.set_setting(f"logch:{key}", str(channel_id))
    bot.rain_log_channel_id = FIXED["rain"]
    pvp.SOS_CHANNEL_ID = FIXED["sos"]
    saved = json.loads(await bot.db.setting("rowager_server_map", "{}") or "{}")
    if not saved:
        return
    mapping = saved["map"]
    mapping.update({"rains": FIXED["rain"], "transactions": FIXED["transactions"], "depolog": FIXED["depolog"],
                    "wager-leaderboard": FIXED["wager-leaderboard"], "latest-bets": FIXED["latest-bets"],
                    "lucky-wins": FIXED["latest-bets"], "big-wins": FIXED["latest-bets"]})
    G["MOONROLL_FIXED_CHANNELS"].clear()
    G["_apply_moonroll_channel_map"](mapping)
    bot.rain_log_channel_id = mapping["rains"]
    bot.withdraw_log_channel_id = mapping["transactions"]
    bot.withdraw_admin_channel_id = mapping["withdraw-requests"]


async def build(interaction):
    guild, ctx, bot = interaction.guild, interaction._ctx, G["bot"]
    if guild is None or interaction.user.id not in owners():
        return await ctx.send("Only an owner can run this, inside a server.")
    perms = guild.me.guild_permissions
    role = guild.get_role(MEMBER_ROLE_ID)
    if role is None:
        return await ctx.send(f"I can't find the member role `{MEMBER_ROLE_ID}` in this server.")
    if not (perms.manage_channels and perms.manage_roles) or role >= guild.me.top_role:
        return await ctx.send("Give me Manage Channels and Manage Roles, and put my role above the member role.")
    await ctx.send("Building the server, this takes a few minutes.")

    ids = {}
    for category_name, channels in LAYOUT.items():
        category = discord.utils.get(guild.categories, name=category_name)
        if category is None:
            category = await guild.create_category(category_name)
        for key, (icon, title, kind) in channels.items():
            setting = f"srv:{guild.id}:{key}"
            mine = guild.get_channel(FIXED.get(key, 0))  # your own channel: use it, leave its permissions
            channel = mine or guild.get_channel(int(await bot.db.setting(setting, "0") or 0))
            if channel is None:
                logs.PUBLIC["_tmp"] = (icon, title)
                name = logs.channel_name("_tmp")
                del logs.PUBLIC["_tmp"]
                channel = await guild.create_text_channel(name, category=category,
                                                          overwrites=rules(guild, role, kind))
                await bot.db.set_setting(setting, str(channel.id))
                if kind == "panel":
                    await channel.send(view=panel_view(key))
                elif kind == "tos":
                    await channel.send(view=tos_view())
            elif mine is None:
                await channel.edit(overwrites=rules(guild, role, kind))
            ids[key] = channel.id
            if key in LOG_KEYS:
                await bot.db.set_setting(f"logch:{key}", str(channel.id))

    # Older channels that everyone could see become member-only. Private ones are left alone.
    ours = set(ids.values())
    for channel in guild.channels:
        if channel.id in ours or isinstance(channel, discord.CategoryChannel):
            continue
        if channel.overwrites_for(guild.default_role).view_channel is False:
            continue
        for target, value in ((role, True), (guild.default_role, False)):
            overwrite = channel.overwrites_for(target)
            overwrite.view_channel = value
            await channel.set_permissions(target, overwrite=overwrite)

    mapping = {k: ids[k] for k in ("tickets", "game-help", "wager-leaderboard", "house-balance", "daily", "promos",
                                   "vip", "latest-bets", "transactions", "general", "vouches", "find-opponent",
                                   "play-1", "play-2", "play-3", "depolog", "withdraw-requests")}
    mapping.update({"rains": ids["rain"], "lucky-wins": ids["latest-bets"], "big-wins": ids["latest-bets"],
                    "announcements": ids["announce"]})
    for setting, key in (("autolb_channel_id", "wager-leaderboard"), ("ticket_panel_channel_id", "tickets"),
                         ("winlog_channel_id", "lucky-wins"), ("bigwin_channel_id", "big-wins"),
                         ("rainlog_channel_id", "rains"), ("wdlog_channel_id", "transactions"),
                         ("wdadmin_channel_id", "withdraw-requests"), ("voucher_channel_id", "vouches"),
                         ("code_channel_id", "promos"), ("depolog_channel_id", "depolog")):
        await bot.db.set_setting(setting, str(mapping[key]))
    await bot.db.set_setting("moonroll_channel_map", json.dumps(mapping))
    for play in ("play-1", "play-2", "play-3"):
        await bot.db.set_setting(G["_betify_setting_key"](play.replace("-", "") + "_channel", guild.id),
                                 str(mapping[play]))
    await bot.db.set_setting("rowager_server_map", json.dumps({"map": mapping, "sos": ids["sos"]}))
    await apply_saved()  # also points deposit and withdraw logs at your channel

    if G.get("_betify_legacy_setup") is not None:
        try:
            await G["_betify_legacy_setup"](interaction, "ticket")
        except Exception as exc:
            print(f"[SETUP] ticket panel: {type(exc).__name__}: {exc}")
    await ctx.send(f"Server ready. Terms gate: <#{ids['tos']}>")


def setup(g):
    G.update(g)
    bot = g["bot"]
    g["_moonroll_setup_server"] = logs.G["build_server"] = build

    # ---- the new owner: owner and withdrawal-admin rights, rain DMs, no requirements
    g["EXTRA_OWNER_IDS"].add(NEW_OWNER_ID)
    config = g["config"]
    config.EXTRA_ADMIN_IDS = list(getattr(config, "EXTRA_ADMIN_IDS", []) or []) + [NEW_OWNER_ID]
    pvp.RAIN_OWNER_ID = NEW_OWNER_ID

    lock_left = g["_tip_lock_left"]

    async def owner_free_lock(user_id):
        if user_id in owners():
            return g["Decimal"]("0")
        return await lock_left(user_id)

    g["_tip_lock_left"] = pvp.G["_tip_lock_left"] = logs.G["_tip_lock_left"] = owner_free_lock

    requirement = pvp.rain_requirement_message

    async def owner_free_requirement(user_id):
        return None if user_id in owners() else await requirement(user_id)

    pvp.rain_requirement_message = owner_free_requirement

    async def on_member_join(member):
        if member.bot:
            return
        channel = member.guild.get_channel(int(await bot.db.setting(f"srv:{member.guild.id}:tos", "0") or 0))
        if channel:
            join_messages[member.id] = await channel.send(
                view=tos_view(f"Welcome {member.mention}! Accept the terms to get access."),
                allowed_mentions=discord.AllowedMentions(users=[member]))

    ready = []

    async def on_ready():
        if ready:
            return
        ready.append(True)
        while getattr(bot.db, "pool", None) is None:
            await asyncio.sleep(1)
        g["EXTRA_OWNER_IDS"].add(NEW_OWNER_ID)
        bot.add_view(tos_view())
        for key in PANELS:
            bot.add_view(panel_view(key))
        await asyncio.sleep(5)  # let the other startup handlers finish first
        await apply_saved()

    bot.add_listener(on_member_join, "on_member_join")
    bot.add_listener(on_ready, "on_ready")
