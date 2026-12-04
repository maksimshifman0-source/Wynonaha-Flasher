import sys
from PIL import Image
src = sys.argv[1]
img = Image.open(src).convert("RGB")
side = max(img.size)
sq = Image.new("RGB", (side, side), (0, 0, 0))
sq.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
sq.resize((256, 256), Image.LANCZOS).save("assets/icon.png")
print("Иконка готова: assets/icon.png")
