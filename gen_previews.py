import os, sys, io, inspect, importlib, math

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJ = os.path.expanduser("~/Desktop/wynonaha-for-windows")
OUT  = os.path.join(PROJ, "assets", "emotions")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, PROJ)
os.chdir(PROJ)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QBuffer
from PIL import Image

app = QApplication([])

main = None
for modname in ("app.main", "main"):
    try:
        main = importlib.import_module(modname)
        break
    except Exception as e:
        print(f"[!] {modname}: {e}")
else:
    sys.exit("не смог импортировать main.py")

cls = None
for name in dir(main):
    obj = getattr(main, name)
    if inspect.isclass(obj) and hasattr(obj, "draw_face_pixmap_legacy"):
        cls = obj
        break
if cls is None:
    sys.exit("класс с draw_face_pixmap_legacy не найден")

fn_fw     = getattr(cls, "draw_face_pixmap", None)
fn_legacy = cls.draw_face_pixmap_legacy

emotions = getattr(main, "CUSTOM_EMOTIONS", [])
if not emotions:
    sys.exit("CUSTOM_EMOTIONS не найден")
print(f"эмоции: {len(emotions)} шт.")
print(emotions)


class Dummy:
    """Заменитель self: знает только то, что просят рендеры."""
    def fw_face_pixmap(self, *a, **kw):
        return None
    def draw_face_pixmap_legacy(self, *a, **kw):
        return None

DUM = Dummy()


def call(fn, emo, tick):
    """Вызов функции отрисовки с подстройкой под её сигнатуру."""
    need = set(inspect.signature(fn).parameters)
    kwargs = {}
    if "self"    in need: kwargs["self"]    = DUM
    if "w"       in need: kwargs["w"]       = W
    if "h"       in need: kwargs["h"]       = H
    if "mono"    in need: kwargs["mono"]    = True
    if "emotion" in need: kwargs["emotion"] = emo
    if "tick"    in need: kwargs["tick"]    = tick
    try:
        return fn(**kwargs)
    except TypeError:
        try:
            return fn(DUM, W, H, True, emo, tick)
        except Exception:
            return None
    except Exception:
        return None


def to_img(pm):
    if pm is None:
        return None
    buf = QBuffer()
    buf.open(QBuffer.WriteOnly)
    pm.toImage().save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data())))


def render(emo, tick):
    """Сначала общий рендер (прошивка+legacy), при неудаче — legacy напрямую."""
    if fn_fw is not None:
        img = to_img(call(fn_fw, emo, tick))
        if img is not None:
            return img
    return to_img(call(fn_legacy, emo, tick))


def animate_static(base, n=24, bob=2, zoom=0.02):
    w, h = base.size
    base = base.convert("RGB")
    bg = base.getpixel((0, 0))
    frames = []
    for k in range(n):
        ph = 2 * math.pi * k / n
        dy = bob * math.sin(ph)
        dz = 1.0 + zoom * math.sin(ph + 1.0)
        nw, nh = max(2, int(round(w * dz))), max(2, int(round(h * dz)))
        img = base.resize((nw, nh), Image.LANCZOS)
        canvas = Image.new("RGB", (w, h), bg)
        canvas.paste(img, ((nw - w) // 2, (nh - h) // 2 - int(round(dy))))
        frames.append(canvas)
    return frames


W, H, TICKS = 160, 128, 60

ok, skip = 0, []
for emo in emotions:
    frames, prev = [], None
    for tick in range(TICKS):
        img = render(emo, tick)
        if img is None:
            break
        data = img.convert("RGB").tobytes()
        if data == prev:
            continue
        prev = data
        frames.append(img)

    if not frames:
        skip.append(emo)
        print(f"[!] {emo}: кадров не получили, пропускаю")
        continue

    synth = False
    if len(frames) <= 2:
        frames = animate_static(frames[0])
        synth = True

    frames[0].save(os.path.join(OUT, f"{emo}.gif"),
                   save_all=True, append_images=frames[1:],
                   duration=120, loop=0, optimize=True)
    tag = " (синтез)" if synth else ""
    print(f"  {emo}: {len(frames)} кадров -> {emo}.gif{tag}")
    ok += 1

print(f"готово: {ok} гифок в {OUT}")
if skip:
    print("без кадров (нет рендера):", ", ".join(skip))
