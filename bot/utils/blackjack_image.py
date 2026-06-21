from PIL import Image

def render_blackjack(player, dealer):
    img = Image.new("RGB", (800, 400), color=(30, 120, 30))

    path = "/tmp/blackjack.png"
    img.save(path)

    return path
