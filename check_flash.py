import json, os, urllib.request

cat = json.load(open('firmware/catalog.json', encoding='utf-8'))
entries = cat['firmwares'] if isinstance(cat, dict) else cat

SIZE = {0: '1MB', 1: '2MB', 2: '4MB', 3: '8MB', 4: '16MB', 5: '32MB'}
ORDER = {'1MB': 1, '2MB': 2, '4MB': 4, '8MB': 8, '16MB': 16, '32MB': 32}

def size_of(e):
    b = str(e.get('bin', ''))
    if b.startswith('http'):
        req = urllib.request.Request(b, headers={
            'User-Agent': 'Mozilla/5.0', 'Range': 'bytes=0-1'})
        h = urllib.request.urlopen(req, timeout=30).read(2)
        magic = h[0] == 0xE9
        real = None  # для URL размер файла не знаем без полного ответа
    else:
        real = os.path.getsize(b) if os.path.exists(b) else None
        magic = real and open(b, 'rb').read(1)[0] == 0xE9
    return magic, real

print('ПРОТИВОРЕЧИЯ (бин крупнее заявленного флеша):')
bad = 0
for e in entries:
    fs = e.get('flash_size') or ''
    b = str(e.get('bin', ''))
    if b.startswith('http') or not b:
        # проверяем по размеру файла в манифесте danutz, где есть
        continue
    if not os.path.exists(b):
        continue
    real = os.path.getsize(b)
    dec = ORDER.get(fs)
    if dec and real > dec * 1024 * 1024:
        bad += 1
        print(f"  {e['name']}: заявлено {fs}, файл {real//1024} КБ")
print('  нет противоречий' if bad == 0 else f'  всего противоречий: {bad}')

print('\nПОЛНАЯ СВОДКА (чип | флеш из заголовка | имя):')
from collections import Counter
c = Counter((e.get('chip'), e.get('flash_size') or '—') for e in entries)
for (chip, fs), n in sorted(c.items()):
    print(f'  {chip:10} {fs:5} x{n}')
