import json, os, hashlib, urllib.request
from collections import Counter

cat = json.load(open('firmware/catalog.json', encoding='utf-8'))
entries = cat['firmwares'] if isinstance(cat, dict) else cat

SIZE = {0:'1MB',1:'2MB',2:'4MB',3:'8MB',4:'16MB',5:'32MB',6:'64MB',7:'128MB'}

def fetch_full(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=300).read()

def decode_at(data, off):
    if len(data) > off + 4 and data[off] == 0xE9:
        return SIZE.get((data[off + 3] >> 4) & 0xF, '')
    return ''

def slugify(s):
    return ''.join(c if c.isalnum() else '_' for c in s).strip('_')[:60]

os.makedirs('firmware/bin/merged', exist_ok=True)
todo = [e for e in entries if str(e.get('bin', '')).startswith('http')
        and not e.get('flash_size')]
print('к разбору:', len(todo))

fixed, still = 0, []
for e in todo:
    name = e.get('name', '?')
    try:
        data = fetch_full(e['bin'])
    except Exception as ex:
        print('  ОШИБКА', name, '-', ex)
        still.append(name)
        continue
    # классический ESP32: загрузчик на 0x1000, до него 0xFF
    fs = decode_at(data, 0) or decode_at(data, 0x1000)
    part_ok = len(data) > 0x8002 and data[0x8000] == 0xAA and data[0x8001] == 0x50
    if fs:
        out = f'firmware/bin/merged/{slugify(name)}.bin'
        open(out, 'wb').write(data)
        e['bin'] = out
        e['flash_size'] = fs
        e['sha256'] = hashlib.sha256(data).hexdigest()
        fixed += 1
        print(f'  OK {name}: флеш {fs}, файл {len(data)//1024} КБ, '
              f'таблица разделов: {"есть" if part_ok else "нет"}')
    else:
        still.append(name)
        print(f'  НЕ ОПОЗНАН {name}: первые байты {data[:8].hex()}')

if isinstance(cat, dict):
    cat['firmwares'] = entries
    out = cat
else:
    out = entries
json.dump(out, open('firmware/catalog.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)

print('\nитог: расшифровано', fixed, '| осталось тайн:', len(still))
for n in still:
    print('  -', n)
print('сводка флеша:', dict(Counter(e.get('flash_size') or '—' for e in entries)))
