from PIL import Image

CARD_W = 120
CARD_H = 174

def card_to_file(card):
    rank = card[:-1]
    suit = card[-1]

    suit_map = {
        "S": "spades",
        "H": "hearts",
        "D": "diamonds",
        "C": "clubs"
    }

    return f"bot/assets/cards/{rank}_of_{suit_map[suit]}.png"

def render_blackjack(player, dealer):
    img = Image.new("RGB", (1000, 500), (30, 120, 30))

    x = 50
    for card in dealer:
        card_img = Image.open(card_to_file(card)).convert("RGBA")
        card_img = card_img.resize((CARD_W, CARD_H))
        img.paste(card_img, (x, 50), card_img)
        x += 130

    x = 50
    for card in player:
        card_img = Image.open(card_to_file(card)).convert("RGBA")
        card_img = card_img.resize((CARD_W, CARD_H))
        img.paste(card_img, (x, 280), card_img)
        x += 130

    path = "/tmp/blackjack.png"
    img.save(path)
    return path
