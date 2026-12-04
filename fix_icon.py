import os
from PIL import Image
cands = [os.path.join("assets", f) for f in os.listdir("assets")
         if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
         and f.lower() not in ("wiring.png", "icon.png")]
if not cands:
    print("ЛОГО НЕ НАЙДЕН — пришли вывод ls -la assets/")
else:
    src = max(cands, key=os.path.getsize)
    print("Использую:", src)
    img = Image.open(src).convert("RGB")
    side = max(img.size)
    sq = Image.new("RGB", (side, side), (0, 0, 0))
    sq.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    sq.resize((256, 256), Image.LANCZOS).save("assets/icon.png")
    print("OK: assets/icon.png создан")
