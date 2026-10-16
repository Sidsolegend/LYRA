# Live JLC cost of the generated BOM (lyra_ring_bom_jlc.csv) for N assembled boards.
# Queries JLC's parts search per LCSC number: library type (basic / preferred / extended), price, stock.
import csv, json, sys, time, urllib.request, os
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2
URL = 'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList'
def look(code):
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 5}).encode()
    r = urllib.request.Request(URL, data=body, headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    for x in json.load(urllib.request.urlopen(r, timeout=30))['data']['componentPageInfo']['list'] or []:
        if x['componentCode'] == code: return x
EXT_FEE = 3.0
rows = list(csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lyra_ring_bom_jlc.csv'))))
parts = fees = 0.0
print('%-22s %-9s %-6s %4s %8s %7s %s' % ('part', 'LCSC', 'lib', 'qty', 'line$', 'stock', 'note'))
for r in rows:
    code = r['LCSC']; qty = len(r['Designator'].split(',')) * N
    if not code.startswith('C'):
        print('%-22s %-9s %-6s %4d %8s %7s %s' % (r['Comment'][:22], code, '?', qty, '-', '-', 'not chosen yet')); continue
    x = look(code); time.sleep(0.3)
    if not x: print('%-22s %-9s NOT FOUND' % (r['Comment'][:22], code)); continue
    lib = {'base': 'basic', 'expand': 'ext'}[x['componentLibraryType']] + ('+pref' if x.get('preferredComponentFlag') else '')
    buy = max(qty, x.get('leastPatchNumber') or 0)              # minimum order padding
    price = next(p['productPrice'] for p in x['componentPrices'] if p['startNumber'] <= buy and (p['endNumber'] == -1 or buy <= p['endNumber']))
    line = buy * price; parts += line
    fee = EXT_FEE if lib == 'ext' else 0.0; fees += fee
    note = ('fee $%.0f' % fee if fee else '') + (' LOW STOCK' if x['stockCount'] < 10 * qty else '')
    print('%-22s %-9s %-6s %4d %8.2f %7d %s' % (r['Comment'][:22], code, lib, buy, line, x['stockCount'], note))
print('\nparts for %d boards: $%.2f   extended-part fees: $%.0f' % (N, parts, fees))
print('JLC order estimate (+ ~$10 Economic setup/stencil, ~$3 PCBs, $5-12 shipping): $%.0f - $%.0f'
      % (parts + fees + 10 + 3 + 5, parts + fees + 10 + 3 + 12))
