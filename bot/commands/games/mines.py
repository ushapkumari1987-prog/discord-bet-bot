import discord
import random
from discord.ext import commands
from discord.ui import View, Button
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, BRAND_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel

GRID = 20
def get_multiplier(cleared: int, mines: int) -> float:
    base = 1.0

    # each safe click increases multiplier harder if mines are higher
    growth = 0.15 + (mines * 0.03)

    mult = base * ((1 + growth) ** cleared)

    # cap so it doesn't break economy
    return round(min(mult, 1000), 2)
active_mines = {}

def _mines_view(game):
    view = View(timeout=300)

    for i in range(GRID):
        revealed = i in game["revealed"]

        btn = Button(
            label="💎" if revealed else "·",
            row=i // 5,
            style=discord.ButtonStyle.success if revealed else discord.ButtonStyle.secondary,
            disabled=revealed
        )

        async def cb(interaction, idx=i):
            if interaction.user.id != game["uid"]:
                return await interaction.response.defer()

            await interaction.response.defer()
            await game["tile_cb"](interaction, idx)

        btn.callback = cb
        view.add_item(btn)

    payout = round(game["bet"] * game["mult"], 2)

    co = Button(
        label=f"💰 Cash Out ${payout:.2f}",
        style=discord.ButtonStyle.success,
        disabled=not game["revealed"]
    )

    async def co_cb(interaction):
        if interaction.user.id != game["uid"]:
            return await interaction.response.defer()

        await interaction.response.defer()
        await game["cash_cb"](interaction)

    co.callback = co_cb
    view.add_item(co)

    return view

class Mines(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="mines", aliases=["mine", "m"])
    async def mines(self, ctx, amount: str = None, mine_count: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount or not mine_count:
            await ctx.reply(embed=error_embed("Usage: `$mines <amount> <1-24>`"))
            return
        try:
            mc = int(mine_count)
        except:
            await ctx.reply(embed=error_embed("Invalid mine count."))
            return
        if mc < 1 or mc > 24:
            await ctx.reply(embed=error_embed("Mines: 1–24"))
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
        if str(ctx.author.id) in active_mines:
            await ctx.reply(embed=error_embed("Finish your current mines game first!"))
            return
        await subtract_balance(str(ctx.author.id), bet)
        force = False
        mine_pos = set(random.sample(range(GRID), mc))
        game = {"uid": ctx.author.id, "bet": bet, "mines": mine_pos, "revealed": set(), "mc": mc, "mult": 1.0, "force": force, "msg": None, "tile_cb": None, "cash_cb": None}
        active_mines[str(ctx.author.id)] = game

        async def tile_cb(interaction, idx):
    g = active_mines.get(str(ctx.author.id))
    if not g:
        return

    uid = str(ctx.author.id)

    is_mine = idx in g["mines"]

    if is_mine:
        active_mines.pop(uid, None)

        await house_wins(g["bet"])

        e = discord.Embed(color=LOSE_COLOR, title="💣 BOOM!")
        e.description = f"You hit a mine! Lost ${g['bet']:.2f}"
        e.set_footer(text=FOOTER)

        await g["msg"].edit(embed=e, view=None)
        return

    # SAFE TILE
    g["revealed"].add(idx)

    g["mult"] = get_multiplier(len(g["revealed"]), g["mc"])

    e = discord.Embed(color=BRAND_COLOR, title="💎 Mines")
    e.description = f"Multiplier: {g['mult']:.2f}x"
    e.set_footer(text=FOOTER)

    await g["msg"].edit(embed=e, view=_mines_view(g))

    cleared = len(g["revealed"])
    g["mult"] = get_multiplier(cleared, mc)

    e = discord.Embed(
        color=BRAND_COLOR,
        title=f"💎 Mines — {mc} mines"
    )

    e.description = (
        f"Cleared **{cleared}** tiles · **{g['mult']:.2f}x**\n"
        f"Cash out: **${g['bet'] * g['mult']:.2f}**"
    )

    e.set_footer(text=FOOTER)

    await g["msg"].edit(embed=e, view=_mines_view(g))
            uid = str(ctx.author.id)
            if is_mine:
                active_mines.pop(uid, None)
                await house_wins(g["bet"])
                await record_bet(uid, interaction.user.display_name, "mines", g["bet"], 0, "lose", 0, f"mines:{mc}")
                e = discord.Embed(color=LOSE_COLOR, title="💣 BOOM!")
                e.description = f"Hit a mine! Lost **${g['bet']:.2f}**"
                e.set_footer(text=FOOTER)
                await g["msg"].edit(embed=e, view=None)
            else:
                g["revealed"].add(idx)
                cleared = len(g["revealed"])
                raw_mult = MULT_TABLE.get(cleared, 1.0)
                g["mult"] = max(1.01, round(raw_mult * (mc / 4.0), 2))
                e = discord.Embed(color=BRAND_COLOR, title=f"💎 Mines — {mc} mines")
                e.description = f"Cleared **{cleared}** tiles · **{g['mult']:.2f}x**\nCash out: **${g['bet'] * g['mult']:.2f}**"
                e.set_footer(text=FOOTER)
                await g["msg"].edit(embed=e, view=_mines_view(g))

        async def cash_cb(interaction):
            g = active_mines.pop(str(ctx.author.id), None)
            if not g:
                return
            payout = round(g["bet"] * g["mult"], 2)
            await add_balance(str(ctx.author.id), payout)
            await house_loses(payout - g["bet"])
            await record_bet(str(ctx.author.id), interaction.user.display_name, "mines", g["bet"], payout, "win", g["mult"])
            e = discord.Embed(color=WIN_COLOR, title="💰 Mines — Cashed Out!")
            e.description = f"**${g['bet']:.2f}** → **${payout:.2f}** ({g['mult']:.2f}x)"
            e.set_footer(text=FOOTER)
            await g["msg"].edit(embed=e, view=None)

        game["tile_cb"] = tile_cb
        game["cash_cb"] = cash_cb
        e = discord.Embed(color=BRAND_COLOR, title=f"💣 Mines — {mc} mines")
        e.description = f"Bet: **${bet:.2f}** · Click tiles to reveal. Avoid mines!"
        e.set_footer(text=FOOTER)
        msg = await ctx.reply(embed=e, view=_mines_view(game))
        game["msg"] = msg

def setup(bot):
    return Mines(bot)
