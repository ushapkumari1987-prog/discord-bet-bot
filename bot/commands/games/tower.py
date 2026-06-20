import discord
import random
import asyncio
import io
from discord.ext import commands
from discord.ui import View, Button
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, BRAND_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel
from bot.utils.image_tower import generate_tower_image, generate_tower_reveal_gif

LEVELS = {
    "easy": {"name": "Easy", "emoji": "🟢", "cols": 4, "traps": 1, "mpr": 1.32},
    "medium": {"name": "Medium", "emoji": "🟡", "cols": 4, "traps": 2, "mpr": 1.98},
    "hard": {"name": "Hard", "emoji": "🔴", "cols": 3, "traps": 2, "mpr": 2.97},
    "expert": {"name": "Expert", "emoji": "🟣", "cols": 3, "traps": 1, "mpr": 1.485},
    "master": {"name": "Master", "emoji": "💀", "cols": 2, "traps": 1, "mpr": 1.98},
}
ROWS = 9
LEVEL_MAP = {
    "1": "easy", "e": "easy", "easy": "easy",
    "2": "medium", "m": "medium", "med": "medium", "medium": "medium",
    "3": "hard", "h": "hard", "hard": "hard",
    "4": "expert", "ex": "expert", "expert": "expert",
    "5": "master", "mas": "master", "master": "master",
}
active_tower = {}

def _tile_view(game, disabled=False):
    cols = game["cfg"]["cols"]
    labels = ["1️⃣", "2️⃣", "3️⃣", "4️⃣"]
    view = View(timeout=300)
    for i in range(cols):
        btn = Button(label=labels[i], style=discord.ButtonStyle.secondary, disabled=disabled)
        async def cb(interaction, idx=i):
            if interaction.user.id != game["uid"]:
                return await interaction.response.defer()
            await interaction.response.defer()
            await game["tile_cb"](interaction, idx)
        btn.callback = cb
        view.add_item(btn)
    payout = round(game["bet"] * game["mult"], 2)
    co = Button(label=f"💰 Cash Out ${payout:.2f}", style=discord.ButtonStyle.success, disabled=disabled or game["row"] == 0)
    async def co_cb(interaction):
        if interaction.user.id != game["uid"]:
            return await interaction.response.defer()
        await interaction.response.defer()
        await game["cash_cb"](interaction)
    co.callback = co_cb
    view.add_item(co)
    return view

class Tower(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="tower", aliases=["tw", "dragon"])
    async def tower(self, ctx, amount: str = None, level_arg: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount:
            await ctx.reply(embed=error_embed("Usage: `$tower <amount> [easy|medium|hard|expert|master]`"))
            return
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        bal = float(user["balance"])
        bet = parse_bet(amount, bal)
        if not bet or bet < MIN_BET or bet > MAX_BET:
            await ctx.reply(embed=error_embed(f"Bet ${MIN_BET:.2f}–${MAX_BET:.0f}"))
            return
        if bet > bal:
            await ctx.reply(embed=error_embed("Insufficient balance."))
            return
        if str(ctx.author.id) in active_tower:
            await ctx.reply(embed=error_embed("Finish your current tower game first!"))
            return

        if not level_arg:
            pick_e = discord.Embed(color=0x5b21b6, title="🐲 Dragon Tower — Choose Difficulty")
            pick_e.description = (
                f"**Bet: ${bet:.2f}**\n\n"
                "🟢 **Easy** — 4 tiles, 1 trap · 1.32x/row\n"
                "🟡 **Medium** — 4 tiles, 2 traps · 1.98x/row\n"
                "🔴 **Hard** — 3 tiles, 2 traps · 2.97x/row\n"
                "🟣 **Expert** — 3 tiles, 1 trap · 1.49x/row\n"
                "💀 **Master** — 2 tiles, 1 trap · 1.98x/row"
            )
            pick_e.set_footer(text="ZeTher Casino • Dragon Tower")
            pv = View(timeout=60)
            chosen = {"lv": None}
            for lk, ld in LEVELS.items():
                b2 = Button(label=f"{ld['emoji']} {ld['name']}", style=discord.ButtonStyle.secondary)
                async def pick_cb(interaction, lv=lk):
                    if interaction.user.id != ctx.author.id:
                        return await interaction.response.defer()
                    chosen["lv"] = lv
                    await interaction.response.defer()
                    pv.stop()
                b2.callback = pick_cb
                pv.add_item(b2)
            pm = await ctx.reply(embed=pick_e, view=pv)
            await pv.wait()
            try:
                await pm.delete()
            except:
                pass
            if not chosen["lv"]:
                await ctx.reply(embed=error_embed("Timed out. Try again."))
                return
            level_arg = chosen["lv"]

        level = LEVEL_MAP.get(level_arg.lower())
        if not level:
            await ctx.reply(embed=error_embed("Invalid difficulty: easy/medium/hard/expert/master"))
            return
        cfg = LEVELS[level]
        await subtract_balance(str(ctx.author.id), bet)
        force = await should_force_lose(str(ctx.author.id), bet)
        game = {"uid": ctx.author.id, "bet": bet, "cfg": cfg, "row": 0, "mult": 1.0, "force": force, "revealed": [], "msg": None, "tile_cb": None, "cash_cb": None}
        active_tower[str(ctx.author.id)] = game

        async def tile_cb(interaction, col):
            g = active_tower.get(str(ctx.author.id))
            if not g:
                return
            row = g["row"]
            traps = g["cfg"]["traps"]
            ncols = g["cfg"]["cols"]
            trap_set = set(random.sample(range(ncols), traps))
            is_trap = (g["force"] and row == 0) or (col in trap_set)
            row_result = [(i not in trap_set) for i in range(ncols)]
            g["revealed"].append(row_result)

            try:
                gif = generate_tower_reveal_gif(ncols, row, g["revealed"][:-1], cfg["name"], cfg["emoji"], g["bet"], g["mult"], row, col)
                gf = discord.File(io.BytesIO(gif), filename="tower.gif")
                re2 = discord.Embed(color=0xfbbf24, title="🐲 Tower — Revealing...").set_image(url="attachment://tower.gif").set_footer(text="ZeTher Casino")
                await g["msg"].edit(embed=re2, attachments=[gf], view=None)
                await asyncio.sleep(1.0)
            except Exception:
                pass

            uid = str(ctx.author.id)
            if is_trap:
                active_tower.pop(uid, None)
                await house_wins(g["bet"])
                await record_bet(uid, interaction.user.display_name, "tower", g["bet"], 0, "lose", 0, f"Level:{cfg['name']}")
                try:
                    li = generate_tower_image(ncols, g["row"], g["revealed"], cfg["name"], cfg["emoji"], g["bet"], g["mult"], game_over="lose")
                    lf = discord.File(io.BytesIO(li), filename="tower.png")
                    le2 = discord.Embed(color=LOSE_COLOR, title="🐲 Tower — 💥 Busted!")
                    le2.description = f"Row **{row + 1}** — Lost **${g['bet']:.2f}**"
                    le2.set_image(url="attachment://tower.png").set_footer(text="ZeTher Casino")
                    await g["msg"].edit(embed=le2, attachments=[lf], view=None)
                except Exception:
                    pass
            else:
                g["row"] += 1
                g["mult"] = round(cfg["mpr"] ** g["row"], 4)
                if g["row"] >= ROWS:
                    active_tower.pop(uid, None)
                    payout = round(g["bet"] * g["mult"], 2)
                    await add_balance(uid, payout)
                    await house_loses(payout - g["bet"])
                    await record_bet(uid, interaction.user.display_name, "tower", g["bet"], payout, "win", g["mult"], "Full clear!")
                    try:
                        wi = generate_tower_image(ncols, g["row"], g["revealed"], cfg["name"], cfg["emoji"], g["bet"], g["mult"], game_over="win")
                        wf = discord.File(io.BytesIO(wi), filename="tower.png")
                        we2 = discord.Embed(color=0xFFD700, title="🐲 Tower — 👑 Full Clear!")
                        we2.description = f"All {ROWS} rows! **${g['bet']:.2f}** → **${payout:.2f}** ({g['mult']:.2f}x)"
                        we2.set_image(url="attachment://tower.png").set_footer(text="ZeTher Casino")
                        await g["msg"].edit(embed=we2, attachments=[wf], view=None)
                    except Exception:
                        pass
                else:
                    try:
                        ci = generate_tower_image(ncols, g["row"], g["revealed"], cfg["name"], cfg["emoji"], g["bet"], g["mult"])
                        cf2 = discord.File(io.BytesIO(ci), filename="tower.png")
                        ce2 = discord.Embed(color=WIN_COLOR, title=f"🐲 Tower — {cfg['emoji']} {cfg['name']}")
                        ce2.description = f"Row **{g['row']}/{ROWS}** ✅ · **{g['mult']:.2f}x** · Cash out: **${g['bet'] * g['mult']:.2f}**"
                        ce2.set_image(url="attachment://tower.png").set_footer(text="ZeTher Casino")
                        await g["msg"].edit(embed=ce2, attachments=[cf2], view=_tile_view(g))
                    except Exception:
                        pass

        async def cash_cb(interaction):
            g = active_tower.pop(str(ctx.author.id), None)
            if not g:
                return
            payout = round(g["bet"] * g["mult"], 2)
            await add_balance(str(ctx.author.id), payout)
            await house_loses(payout - g["bet"])
            await record_bet(str(ctx.author.id), interaction.user.display_name, "tower", g["bet"], payout, "win", g["mult"])
            try:
                coi = generate_tower_image(cfg["cols"], g["row"], g["revealed"], cfg["name"], cfg["emoji"], g["bet"], g["mult"], game_over="win")
                cof = discord.File(io.BytesIO(coi), filename="tower.png")
                coe = discord.Embed(color=WIN_COLOR, title="🐲 Tower — 💰 Cashed Out!")
                coe.description = f"**${g['bet']:.2f}** → **${payout:.2f}** ({g['mult']:.2f}x)"
                coe.set_image(url="attachment://tower.png").set_footer(text="ZeTher Casino")
                await g["msg"].edit(embed=coe, attachments=[cof], view=None)
            except Exception:
                pass

        game["tile_cb"] = tile_cb
        game["cash_cb"] = cash_cb
        img_bytes = generate_tower_image(cfg["cols"], 0, [], cfg["name"], cfg["emoji"], bet, 1.0)
        f0 = discord.File(io.BytesIO(img_bytes), filename="tower.png")
        e0 = discord.Embed(color=BRAND_COLOR, title=f"🐲 Dragon Tower — {cfg['emoji']} {cfg['name']}")
        e0.description = f"**${bet:.2f}** · Pick a tile to climb!"
        e0.set_image(url="attachment://tower.png").set_footer(text="ZeTher Casino")
        msg = await ctx.reply(embed=e0, file=f0, view=_tile_view(game))
        game["msg"] = msg

def setup(bot):
    return Tower(bot)
