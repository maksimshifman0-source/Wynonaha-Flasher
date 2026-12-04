import json, os, urllib.request
from collections import Counter

cat = json.load(open('firmware/catalog.json', encoding='utf-8'))
entries = cat['firmwares'] if isinstance(cat, dict) else cat

SIZE = {0:'1MB',1:'2MB',2:'4MB',3:'8MB',4:'16MB',5:'32MB',6:'64MB',7:'128MB'}

PSRAM = {
    'bruce-1.17-esp32s3devkitc1psram': '8MB PSRAM',
    'bruce-1.17-reaper': '8MB PSRAM',
    'bruce-1.17-smoochieeboard': '8MB PSRAM',
    'bruce-1.17-lilygotdeckpro': '8MB PSRAM',
    'bruce-1.17-lilygotwatchs3': '8MB PSRAM',
    'bruce-1.17-lilygotwatchultra': '8MB PSRAM',
}

def fetch_head(url):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0', 'Range': 'bytes=0-8319'})
    return urllib.request.urlopen(req, timeout=60).read(8320)

def decode(buf):
    for off in (0, 8192):  # 8192 — случай C5, загрузчик не на нуле
        if len(buf) > off + 4 and buf[off] == 0xE9:
            return SIZE.get((buf[off + 3] >> 4) & 0xF, '')
    return ''

filled = unknown = 0
for e in entries:
    b = str(e.get('bin', ''))
    if not b:
        continue
    if b.startswith('http'):
        try:
            h = fetch_head(b)
        except Exception as ex:
            print('  ОШИБКА ', e.get('name'), '-', ex)
            h = b''
    elif '/merged/' in b and os.path.exists(b):
        h = open(b, 'rb').read(8320)
    else:
        continue
    fs = decode(h)
    filled += 1 if fs else 0
    unknown += 0 if fs else 1
    e['flash_size'] = fs
    if e.get('name') == 'Flipper s3 mini':
        e['psram'] = '2MB PSRAM'
    elif str(e.get('id', '')).startswith('bruce-'):
        e['psram'] = PSRAM.get(e['id'], '')
    else:
        e['psram'] = ''
    print(f"  {e.get('chip','?'):9} {fs or '—':5} {e.get('name')}")

if isinstance(cat, dict):
    cat['firmwares'] = entries
    out = cat
else:
    out = entries
json.dump(out, open('firmware/catalog.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)

print()
print('определено:', filled, '| не определилось:', unknown)
print('сводка:', dict(Counter(e.get('flash_size') or '—' for e in entries)))
