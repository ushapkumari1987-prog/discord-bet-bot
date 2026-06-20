import discord

BRAND_COLOR = 0x00E676
WIN_COLOR   = 0x00E676
LOSE_COLOR  = 0xFF3333
FOOTER      = "ZeTher Casino  •  All commands use $ prefix"
MIN_BET     = 0.10
MAX_BET     = 1000.0

def base_embed(): 
    return discord.Embed(color=BRAND_COLOR).set_footer(text=FOOTER)

def win_embed(title, desc): 
    return discord.Embed(color=WIN_COLOR, title=f"✅ {title}", description=desc).set_footer(text=FOOTER)

def lose_embed(title, desc): 
    return discord.Embed(color=LOSE_COLOR, title=f"❌ {title}", description=desc).set_footer(text=FOOTER)

def error_embed(desc): 
    return discord.Embed(color=LOSE_COLOR, description=f"❌ {desc}").set_footer(text=FOOTER)

def parse_bet(arg: str, balance: float):
    if arg.lower() == "all": 
        return round(balance, 2)
    if arg.lower() == "half": 
        return round(balance / 2, 2)
    try:
        val = float(arg)
        return round(val, 2) if val > 0 else None
    except ValueError:
        return None
