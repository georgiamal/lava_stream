from PIL import Image

img = Image.open("./resources/icons/pause-button_black.png").convert("RGBA")
pixels = img.load()

for y in range(img.height):
    for x in range(img.width):
        r, g, b, a = pixels[x, y]
        # if pixel is not transparent and is dark (blackish)
        if a > 0 and r < 50 and g < 50 and b < 50:
            pixels[x, y] = (255, 255, 255, a)

img.save("./resources/icons/pause-button_white.png")