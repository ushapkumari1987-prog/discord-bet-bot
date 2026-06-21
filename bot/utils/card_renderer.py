from PIL import Image
import os

SUITS = {
    "C": "clubs",
    "D": "diamonds",
    "H": "hearts",
    "S": "spades"
}

def card_file(card):
    rank = card[:-1]
    suit = SUITS[card[-1]]
    return f"assets/cards/{rank}_of_{suit}.png"

def render_blackjack(player_cards, dealer_cards, output="blackjack.png"):
    cards = []

    for card in player_cards + dealer_cards:
        path = card_file(card)
        cards.append(Image.open(path).convert("RGBA"))

    width = sum(img.width for img in cards)
    height = max(img.height for img in cards)

    canvas = Image.new("RGBA", (width, height), (0, 100, 0, 255))

    x = 0
    for img in cards:
        canvas.paste(img, (x, 0), img)
        x += img.width

    canvas.save(output)
    return output
