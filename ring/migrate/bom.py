# LYRA ring cost notes, built from the real order BOM (kicad/jlc/lyra_ring_bom_jlc.csv) with live
# JLCPCB parts-API prices and library types. Re-run any time: python3 bom.py  (writes lyra_bom.csv)
# lib: base = no fee, preferred = fee normally waived on Economic, expand = ~$3 setup fee each
import csv, json, urllib.request
BOARDS = 3
URL = 'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList'

def lookup(code):
    req = urllib.request.Request(URL, data=json.dumps({"keyword": code, "currentPage": 1, "pageSize": 5}).encode(),
                                 headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    hit = [x for x in json.load(urllib.request.urlopen(req, timeout=30))['data']['componentPageInfo']['list'] or []
           if x['componentCode'] == code][0]
    return hit['componentLibraryType'], hit['componentPrices'][0]['productPrice']

rows, parts, ext = [], 0.0, []
for b in csv.DictReader(open('kicad/jlc/lyra_ring_bom_jlc.csv')):
    qty = len(b['Designator'].split(','))
    lib, unit = lookup(b['LCSC'])
    line = qty * unit * BOARDS; parts += line
    if lib == 'expand': ext.append(b['Comment'])
    rows.append([b['Designator'], b['Comment'], b['Footprint'], b['LCSC'], lib, qty, unit, round(line, 3)])
with open('lyra_bom.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['ref', 'part', 'footprint', 'LCSC', 'lib', 'qty_per_board', 'unit_usd', 'line_usd_%d_boards' % BOARDS])
    w.writerows(rows)
print('parts for %d boards: $%.2f' % (BOARDS, parts))
print('extended parts (~$3 setup fee each): %d -> $%d  [%s]' % (len(ext), 3 * len(ext), ', '.join(ext)))
