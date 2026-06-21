import discord
import random
from discord.ext import commands
from discord.ui import View, Button
from db.helpers import get_or_create_user, subtract_balance, add_balance, record_bet, house_wins, house_loses, should_force_lose
from bot.utils.embeds import WIN_COLOR, LOSE_COLOR, BRAND_COLOR, FOOTER, error_embed, parse_bet, MIN_BET, MAX_BET
from bot.utils.channel_guard import require_gamble_channel
from bot.utils.blackjack_image import render_blackjack

SUITS = ["H", "D", "C", "S"]

DECK = []
for suit in SUITS:
    for rank in ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]:
        DECK.append(f"{rank}{suit}")
def hand_val(hand):
    total = 0
    aces = 0

    for card in hand:
        rank = card[:-1]

        if rank == "A":
            total += 11
            aces += 1
        elif rank in ("J", "Q", "K"):
            total += 10
        else:
            total += int(rank)

    while total > 21 and aces:
        total -= 10
        aces -= 1

    return total

def hstr(hand):
    return " ".join(f"`{c}`" for c in hand)

active_bj = {}

class Blackjack(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="blackjack", aliases=["bj", "21"])
    async def blackjack(self, ctx, amount: str = None):
        if not await require_gamble_channel(ctx):
            return
        if not amount:
            await ctx.reply(embed=error_embed("Usage: `$blackjack <amount>`"))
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
        if str(ctx.author.id) in active_bj:
            await ctx.reply(embed=error_embed("Finish your current blackjack game first!"))
            return
        await subtract_balance(str(ctx.author.id), bet)
        force = await should_force_lose(str(ctx.author.id), bet)
        deck = DECK * 4
        random.shuffle(deck)
        player = [deck.pop(), deck.pop()]
        dealer = [deck.pop(), deck.pop()]
        
        print("PLAYER:", player)
        print("DEALER:", dealer)
        
        game = {"uid": ctx.author.id, "bet": bet, "player": player, "dealer": dealer, "deck": deck, "force": force, "msg": None}
        active_bj[str(ctx.author.id)] = game

        def _view():
            v = View(timeout=120)
            hit = Button(label="Hit", style=discord.ButtonStyle.primary)
            stand = Button(label="Stand", style=discord.ButtonStyle.secondary)
            async def hit_cb(i):
                await _act(i, "hit")
            async def stand_cb(i):
                await _act(i, "stand")
            hit.callback = hit_cb
            stand.callback = stand_cb
            v.add_item(hit)
            v.add_item(stand)
            return v

        async def _act(interaction, action):
            if interaction.user.id != game["uid"]:
                return await interaction.response.defer()
            await interaction.response.defer()
            g = active_bj.get(str(ctx.author.id))
            if not g:
                return
            uid = str(ctx.author.id)
            if action == "hit":
                g["player"].append(random.choice(DECK))
                pv = hand_val(g["player"])
                if pv > 21:
                    active_bj.pop(uid, None)
                    await house_wins(g["bet"])
                    await record_bet(uid, interaction.user.display_name, "blackjack", g["bet"], 0, "lose", 0)
                    e = discord.Embed(color=LOSE_COLOR, title="🃏 Blackjack — Bust!")
                    e.description = f"Your: {hstr(g['player'])} = **{pv}**\nLost **${g['bet']:.2f}**"
                    e.set_footer(text=FOOTER)
                    await g["msg"].edit(embed=e, view=None)
                    return
                e = discord.Embed(color=BRAND_COLOR, title="🃏 Blackjack")
                e.description = f"Your: {hstr(g['player'])} = **{pv}**\nDealer: `{g['dealer'][0]}` + `?`"
                e.set_footer(text=FOOTER)
                await g["msg"].edit(embed=e, view=_view())
            else:
                while hand_val(g["dealer"]) < 17:
                    g["dealer"].append(random.choice(DECK))
                pv = hand_val(g["player"])
                dv = hand_val(g["dealer"])
                active_bj.pop(uid, None)
                won = (not g["force"]) and (dv > 21 or (pv <= 21 and pv > dv))
                push = pv == dv and pv <= 21 and not g["force"]
                if won:
                    payout = round(g["bet"] * 2, 2)
                    await add_balance(uid, payout)
                    await house_loses(g["bet"])
                    await record_bet(uid, interaction.user.display_name, "blackjack", g["bet"], payout, "win", 2.0)
                    e = discord.Embed(color=WIN_COLOR, title="🃏 Blackjack — You Win!")
                    e.description = f"Your: {hstr(g['player'])} = **{pv}**\nDealer: {hstr(g['dealer'])} = **{dv}**\nWon **${payout:.2f}**"
                elif push:
                    await add_balance(uid, g["bet"])
                    await record_bet(uid, interaction.user.display_name, "blackjack", g["bet"], g["bet"], "win", 1.0)
                    e = discord.Embed(color=BRAND_COLOR, title="🃏 Blackjack — Push!")
                    e.description = f"Your: {hstr(g['player'])} = **{pv}**\nDealer: {hstr(g['dealer'])} = **{dv}**\nBet returned."
                else:
                    await house_wins(g["bet"])
                    await record_bet(uid, interaction.user.display_name, "blackjack", g["bet"], 0, "lose", 0)
                    e = discord.Embed(color=LOSE_COLOR, title="🃏 Blackjack — Dealer Wins")
                    e.description = f"Your: {hstr(g['player'])} = **{pv}**\nDealer: {hstr(g['dealer'])} = **{dv}**\nLost **${g['bet']:.2f}**"
                e.set_footer(text=FOOTER)
                await g["msg"].edit(embed=e, view=None)

        pv = hand_val(player)
        e = discord.Embed(color=BRAND_COLOR, title="🃏 Blackjack")
        e.description = f"Your: {hstr(player)} = **{pv}**\nDealer: `{dealer[0]}` + `?`"
        e.set_footer(text=FOOTER)
        image_path = render_blackjack(player, [dealer[0]])

        file = discord.File(image_path, filename="blackjack.png")
        e.set_image(url="attachment://blackjack.png")

        msg = await ctx.reply(
            embed=e,
            file=file,
            view=_view()
        )

        game["msg"] = msg

def setup(bot):
    return Blackjack(bot)
