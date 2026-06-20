import discord
from discord.ext import commands
from db.helpers import get_or_create_user, subtract_balance, get_pool
from bot.utils.embeds import BRAND_COLOR, FOOTER, error_embed, parse_bet

class Withdraw(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="withdraw", aliases=["wd", "cashout"])
    async def withdraw(self, ctx, coin: str = None, amount: str = None, address: str = None):
        if not coin or not amount or not address:
            await ctx.reply(embed=error_embed("Usage: `$withdraw <ltc|sol> <amount> <address>`"))
            return
        if coin.lower() not in ("ltc", "sol"):
            await ctx.reply(embed=error_embed("Coin must be `ltc` or `sol`"))
            return
        user = await get_or_create_user(str(ctx.author.id), ctx.author.display_name)
        if not user["withdraw_allowed"]:
            await ctx.reply(embed=error_embed("Withdrawals disabled for your account."))
            return
        bal = float(user["balance"])
        bet = parse_bet(amount, bal)
        if not bet or bet < 5.0:
            await ctx.reply(embed=error_embed("Minimum withdrawal is **$1.00**"))
            return
        if bet > bal:
            await ctx.reply(embed=error_embed("Insufficient balance."))
            return
        await subtract_balance(str(ctx.author.id), bet)
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO withdrawals (discord_id,username,coin,address,usd_amount,status) VALUES ($1,$2,$3,$4,$5,'pending')",
                str(ctx.author.id), ctx.author.display_name, coin.lower(), address, bet)
        e = discord.Embed(color=BRAND_COLOR, title="<:stolen_emoji_blaze:1517931605270724791>Withdrawal Queued")
        e.description = f"**${bet:.2f}** → {coin.upper()}\nAddress: `{address}`\nProcessed within ~15 minutes."
        e.set_footer(text=FOOTER)
        await ctx.reply(embed=e)

def setup(bot):
    return Withdraw(bot)
