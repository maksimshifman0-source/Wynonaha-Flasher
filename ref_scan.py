
import re, os, glob

cands = sorted(glob.glob('/home/shigo/Desktop/*DIY*.html'),
               key=os.path.getsize, reverse=True)
assert cands, 'HTML-файл не наеден на рабочем столе'
P = cands[0]
s = open(P, encoding='utf-8', errors='replace').read()
print('файл:', P, '-', len(s), 'символов')

outdir = '/home/shigo/Desktop/wynonaha-for-windows/ref'
os.makedirs(outdir, exist_ok=True)
out = open(os.path.join(outdir, 'danutz_scan.txt'), 'w', encoding='utf-8')

def log(*a):
    line = ' '.join(str(x) for x in a)
    print(line); out.write(line + '\n'); return line

hrefs = re.findall(r'href=["\']([^"\']+)["\']', s)
log('== ВСЕГО HREF:', len(hrefs))
interesting = [x for x in dict.fromkeys(hrefs)
               if re.search(r'detail|tool|firmware|\.bin|cloudflare|r2\.dev|pub-|api|\.json|supabase|firestore', x, re.I)]
log('== ИНТЕРЕСНЫХ ССЫЛОҚ:', len(interesting))
for x in interesting:
    log('  LINK:', x)

bins = re.findall(r'https?://[^\s"\'<>\\]+\.bin[^\s"\'<>\\]*', s)
log('== ПРЯМЫХ .bin В ФАЙЛЕ:', len(set(bins)))
for x in sorted(set(bins)):
    log('  BIN:', x)

scripts = re.findall(r'src=["\']([^"\']+\.js[^"\']*)["\']', s)
log('== СКРИПТОВ:', len(scripts))
for x in scripts:
    log('  JS:', x)

urls = re.findall(r'["\'](https?://[^"\']{8,200})["\']', s)
api = [x for x in dict.fromkeys(urls)
       if re.search(r'json|api|firestore|supabase|firebase|r2|pub-|bin|firmware|tool', x, re.I)]
log('== ПОДОЗРИТЕЛЬНЫХ URL В СТРОКАХ:', len(api))
for x in api[:80]:
    log('  URL:', x)

out.close()
print('SCAN OK -> ref/danutz_scan.txt')
